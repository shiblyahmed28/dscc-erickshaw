"""Data migration (P4.1): applications that were paid before invoices existed (a mock-paid form
fee in ``form_data.form_fee`` or a counter receipt number) get a PAID invoice, so the ``FEE_PAID``
gate, which now reads invoices, keeps passing for them. Reversible: the backfilled invoices are
recognised by their note and removed."""

from decimal import Decimal

from django.db import migrations
from django.db.models import Q

NOTE = "backfilled by P4.1"


def _fee(FeeType, code, day):
    return (
        FeeType.objects.filter(code=code, effective_from__lte=day, is_active=True)
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=day))
        .order_by("-effective_from")
        .first()
    )


def _next_no(NumberSequence, year):
    key = f"INV-{year}"
    seq, _ = NumberSequence.objects.get_or_create(key=key, defaults={"next_value": 1})
    n = seq.next_value
    seq.next_value = n + 1
    seq.save(update_fields=["next_value"])
    return f"INV-{year}-{n:06d}"


def forwards(apps, schema_editor):
    Application = apps.get_model("workflow", "Application")
    Document = apps.get_model("workflow", "ApplicationDocument")
    FeeType = apps.get_model("finance", "FeeType")
    Invoice = apps.get_model("finance", "Invoice")
    Line = apps.get_model("finance", "InvoiceLine")
    NumberSequence = apps.get_model("core", "NumberSequence")

    qs = Application.objects.filter(type__in=["NEW", "REGULARISE"]).exclude(state="DRAFT")
    for app in qs.order_by("created_at"):
        if Invoice.objects.filter(application=app, kind="APPLICATION").exists():
            continue
        form_fee = (app.form_data or {}).get("form_fee") or {}
        receipt = (
            Document.objects.filter(application=app, doc_type="FEE_RECEIPT")
            .exclude(reference="")
            .first()
        )
        if form_fee.get("status") != "PAID" and receipt is None:
            continue
        day = (app.submitted_at or app.created_at).date()
        summary = ((app.form_data or {}).get("vehicle") or {}).get("summary") or {}
        capacity = summary.get("capacity") if summary.get("capacity") in (2, 4) else 4
        fees = [f for f in (_fee(FeeType, "FORM", day), _fee(FeeType, f"REG_{capacity}P", day)) if f]
        if not fees:
            continue
        subtotal = sum((f.amount for f in fees), Decimal("0"))
        invoice = Invoice.objects.create(
            invoice_no=_next_no(NumberSequence, day.year),
            kind="APPLICATION",
            payer_person=app.applicant_person,
            application=app,
            issue_date=day,
            due_date=day,
            subtotal=subtotal,
            total=subtotal,
            paid_total=subtotal,
            status="PAID",
            paid_channel="MOCK" if form_fee.get("status") == "PAID" else "COUNTER",
            paid_ref=(form_fee.get("ref") or (receipt.reference if receipt else ""))[:60],
            paid_at=app.submitted_at or app.created_at,
            note=NOTE,
        )
        for f in fees:
            Line.objects.create(
                invoice=invoice,
                fee_type=f,
                code=f.code,
                description_bn=f.name_bn,
                description_en=f.name_en,
                quantity=1,
                unit_amount=f.amount,
                line_total=f.amount,
            )


def backwards(apps, schema_editor):
    Invoice = apps.get_model("finance", "Invoice")
    Line = apps.get_model("finance", "InvoiceLine")
    ids = list(Invoice.objects.filter(note=NOTE).values_list("pk", flat=True))
    Line.objects.filter(invoice_id__in=ids).delete()
    Invoice.objects.filter(pk__in=ids).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("finance", "0003_invoices"),
        ("workflow", "0005_appeals"),
        ("core", "0008_event_log"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
