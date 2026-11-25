"""W3.1 data: the two payees, the channel master, and the payee of every existing fee type,
invoice and Mushak-6.3 (the demo data; FITNESS fees go to the treasury, everything else to DSCC).
The FORM fee is no longer subject to VAT by default."""

from django.db import migrations

PAYEES = [
    ("DSCC", "ঢাকা দক্ষিণ সিটি কর্পোরেশন", "Dhaka South City Corporation", "DSCC"),
    ("GOB_TREASURY", "গণপ্রজাতন্ত্রী বাংলাদেশ সরকারের কোষাগার", "Government of Bangladesh treasury", "TREASURY"),
]

# code, bn, en, kind, logo, is_online, sort
CHANNELS = [
    ("BKASH", "বিকাশ", "bKash", "WALLET", "bkash", True, 10),
    ("EKPAY", "ইকপে", "EkPay", "WALLET", "ekpay", True, 20),
    ("JANATA", "জনতা ব্যাংক", "Janata Bank", "BANK", "janata", True, 30),
    ("DHAKA_BANK", "ঢাকা ব্যাংক", "Dhaka Bank", "BANK", "dhaka-bank", True, 40),
    ("BRAC", "ব্র্যাক ব্যাংক", "BRAC Bank", "BANK", "brac", True, 50),
    ("MTB", "মিউচুয়াল ট্রাস্ট ব্যাংক", "Mutual Trust Bank", "BANK", "mtb", True, 60),
    ("COMMUNITY", "কমিউনিটি ব্যাংক", "Community Bank", "BANK", "community", True, 70),
    ("SHIMANTO", "সীমান্ত ব্যাংক", "Shimanto Bank", "BANK", "shimanto", True, 80),
    ("DBBL_NEXUS", "ডিবিবিএল নেক্সাস ও কার্ড", "DBBL Nexus and Card", "CARD", "dbbl", True, 90),
    ("COUNTER", "কাউন্টারে", "Over the counter", "COUNTER", "counter", False, 100),
    ("PAY_ORDER", "পে অর্ডার", "Pay order", "PAY_ORDER", "pay-order", False, 110),
]


def forwards(apps, schema_editor):
    Payee = apps.get_model("finance", "Payee")
    Channel = apps.get_model("finance", "PaymentChannel")
    FeeType = apps.get_model("finance", "FeeType")
    Invoice = apps.get_model("finance", "Invoice")
    Mushak = apps.get_model("finance", "Mushak63")
    Organisation = apps.get_model("iam", "Organisation")

    payees = {}
    for code, bn, en, org_code in PAYEES:
        payees[code], _ = Payee.objects.get_or_create(
            code=code,
            defaults={
                "name_bn": bn,
                "name_en": en,
                "organisation": Organisation.objects.filter(code=org_code).first(),
            },
        )
    for code, bn, en, kind, logo, online, sort in CHANNELS:
        Channel.objects.get_or_create(
            code=code,
            defaults={
                "name_bn": bn,
                "name_en": en,
                "kind": kind,
                "logo": logo,
                "is_online": online,
                "sort_order": sort,
            },
        )
    treasury, dscc = payees["GOB_TREASURY"], payees["DSCC"]
    FeeType.objects.filter(code="FITNESS", payee__isnull=True).update(payee=treasury)
    FeeType.objects.filter(payee__isnull=True).update(payee=dscc)
    for invoice in Invoice.objects.filter(payee__isnull=True):
        invoice.payee = treasury if invoice.kind == "FITNESS" else dscc
        invoice.save(update_fields=["payee"])
    for row in Mushak.objects.filter(payee__isnull=True).select_related("invoice"):
        row.payee = row.invoice.payee
        row.save(update_fields=["payee"])
    # the form fee is a service charge, not subject to VAT by default: the version in force now
    # only (earlier versions are history; invoices already issued keep their stored VAT)
    FeeType.objects.filter(code="FORM", effective_to__isnull=True).update(vat_applicable=False)
    # Mushaks already issued for the treasury keep their numbers (drawn from DSCC's series); the
    # treasury's own series continues after the highest of them so (payee, year, seq) stays unique
    Sequence = apps.get_model("core", "NumberSequence")
    for fy in Mushak.objects.filter(payee=treasury).values_list("fiscal_year", flat=True).distinct():
        top = max(
            Mushak.objects.filter(payee=treasury, fiscal_year=fy).values_list("seq", flat=True)
        )
        Sequence.objects.update_or_create(
            key=f"MUSHAK63-GOB_TREASURY-{fy}", defaults={"next_value": top + 1}
        )


def backwards(apps, schema_editor):
    """The payees and channels go with the tables; only the VAT flag change is not restored."""


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0011_w12_versioned_settings"),
        ("finance", "0010_w31_payees_channels"),
        ("iam", "0011_w21_otp_citizen_phone"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
