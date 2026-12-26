"""P4.2: payment channels, the mock gateway, idempotency, query-before-paid, bank deposits,
reversal, receipts, secret scrubbing and access rules."""

import base64
import io
import threading
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

import pytest
from django.core.management import call_command
from django.db import connection
from django.utils import timezone
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.core import storage
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog, EventLog
from apps.finance import invoices, payments
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.models import Invoice, Mushak63, Payment, Receipt
from integrations.payments import (
    ChannelNotAvailable,
    PaymentDocsRequired,
    available_online_channels,
    get_gateway,
)
from integrations.payments.mock import MOCK_DELAY_SECONDS, MockGateway, sign
from integrations.payments.scrub import scrub

pytestmark = pytest.mark.django_db
F = "/api/v1/finance/"
ONLINE = ["BKASH", "NAGAD", "ROCKET", "SSLCOMMERZ"]
# W3.1: the other payment-page buttons, each the labelled mock
NEW_ONLINE = ["EKPAY", "JANATA", "DHAKA_BANK", "BRAC", "MTB", "COMMUNITY", "SHIMANTO", "DBBL_NEXUS"]


@pytest.fixture(autouse=True)
def _env(monkeypatch, settings):
    call_command("seed_fees", verbosity=0)
    settings.PAYMENT_MODE = "mock"
    settings.PUBLIC_BASE_URL = "http://testserver"
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: objects[key][:max_bytes])
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (
            f"https://files.test/{key}",
            timezone.now() + timedelta(minutes=5),
        ),
    )
    monkeypatch.setattr(
        "django.db.transaction.on_commit", lambda fn, *a, **k: fn()
    )  # run commit hooks (receipt PDF, events) inline
    return objects


@pytest.fixture
def actor(django_user_model):
    from apps.iam.testing import give_counter_rights

    return give_counter_rights(
        django_user_model.objects.create_user("p@dscc.local", "pw-12345-test", user_type="STAFF")
    )


@pytest.fixture
def invoice(actor):
    return invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])


def staff(django_user_model, grant, *codes):
    user = django_user_model.objects.create_user(
        f"s{django_user_model.objects.count()}@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, *codes)
    return user


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


def start(actor, invoice, channel="BKASH", **kw):
    return payments.start_online_payment(
        actor=actor,
        invoice_id=invoice.pk,
        channel=channel,
        return_url="http://testserver/citizen/payments/return",
        **kw,
    )


def through_checkout(payment, outcome="SUCCESS"):
    """What the payer's browser does: open the hosted page, press a button, follow the redirect."""
    c = api()
    page = c.get(urlparse(payment.redirect_url).path)
    assert page.status_code == 200 and payment.payment_no in page.content.decode()
    back = c.post(urlparse(payment.redirect_url).path, {"outcome": outcome})
    assert back.status_code == 302
    final = c.get(back["Location"])  # the backend return view confirms, then redirects on
    assert final.status_code == 302 and "payment=" + payment.payment_no in final["Location"]
    payment.refresh_from_db()
    return payment


# ------------------------------------------------------------------ mock gateway flows


@pytest.mark.parametrize("channel", ONLINE)
def test_every_channel_pays_through_the_mock_checkout(actor, invoice, channel):
    p = start(actor, invoice, channel)
    assert p.status == "INITIATED" and p.amount == invoice.balance and p.currency == "BDT"
    assert "/finance/mock-gateway/checkout/" in p.redirect_url
    through_checkout(p, "SUCCESS")
    invoice.refresh_from_db()
    assert p.status == "SUCCESS" and invoice.status == InvoiceStatus.PAID
    assert invoice.paid_channel == channel and invoice.paid_ref == p.payment_no
    assert p.receipt.receipt_no.startswith("RCP-") and p.gateway_txn_id.startswith("MOCKTXN-")
    assert EventLog.objects.filter(code="payment.received").count() == 1


@pytest.mark.parametrize(("outcome", "state"), [("FAILED", "FAILED"), ("CANCELLED", "CANCELLED")])
def test_fail_and_cancel_leave_the_invoice_unpaid(actor, invoice, outcome, state):
    p = through_checkout(start(actor, invoice), outcome)
    invoice.refresh_from_db()
    assert p.status == state and invoice.status == InvoiceStatus.UNPAID
    assert not Receipt.objects.filter(payment=p).exists()
    # only a failure is news: who cancelled it knows, and "failed" would be untrue (X18 B-116)
    assert EventLog.objects.filter(code="payment.failed").exists() is (outcome == "FAILED")


def test_delay_stays_pending_until_the_poller_finds_it(actor, invoice, monkeypatch):
    p = through_checkout(start(actor, invoice), "DELAY")
    assert p.status == "PENDING"
    payments.poll_pending(now=timezone.now() + timedelta(minutes=5))  # provider still undecided
    p.refresh_from_db()
    assert p.status == "PENDING"
    monkeypatch.setattr("integrations.payments.mock.MOCK_DELAY_SECONDS", 0)
    stats = payments.poll_pending(now=timezone.now() + timedelta(minutes=5))
    p.refresh_from_db()
    invoice.refresh_from_db()
    assert p.status == "SUCCESS" and invoice.status == InvoiceStatus.PAID and stats["paid"] == 1
    assert MOCK_DELAY_SECONDS == 60


def test_the_poller_cancels_an_attempt_nobody_finished(actor, invoice):
    p = start(actor, invoice)
    Payment.objects.filter(pk=p.pk).update(created_at=timezone.now() - timedelta(minutes=90))
    stats = payments.poll_pending()
    p.refresh_from_db()
    assert p.status == "CANCELLED" and p.failure_code == "EXPIRED" and stats["cancelled"] == 1


def test_a_new_attempt_cancels_the_stale_one(actor, invoice):
    first = start(actor, invoice)
    second = start(actor, invoice, "NAGAD")
    first.refresh_from_db()
    assert first.status == "CANCELLED" and first.failure_code == "SUPERSEDED"
    assert second.status == "INITIATED"
    assert Payment.objects.filter(invoice=invoice, status__in=["INITIATED", "PENDING"]).count() == 1


def test_a_stale_attempt_that_was_paid_blocks_a_second_payment(actor, invoice):
    first = start(actor, invoice)
    through_checkout(first, "SUCCESS")
    with pytest.raises(BusinessRuleError) as e:
        start(actor, invoice, "NAGAD")
    assert e.value.code == "INVOICE_ALREADY_PAID"


# ------------------------------------------------------------------ idempotency


def callback_body(payment, outcome="SUCCESS"):
    txn = f"MOCKTXN-{payment.payment_no}"
    return {
        "ref": payment.payment_no,
        "outcome": outcome,
        "txn": txn,
        "sig": sign(payment.payment_no, outcome, txn),
    }


def arm(payment):
    """The mock provider has recorded the payment as made (its own state, read by ``query``)."""
    payments.mock_checkout_action(payment_no=payment.payment_no, outcome="DELAY")
    Payment.objects.filter(pk=payment.pk).update(
        raw_response={
            "mock": {
                "outcome": "SUCCESS",
                "txn": f"MOCKTXN-{payment.payment_no}",
                "at": timezone.now().isoformat(),
                "amount": str(payment.amount),
            }
        }
    )


def test_the_same_callback_twice_makes_one_payment_and_one_receipt(actor, invoice):
    p = start(actor, invoice)
    arm(p)
    c = api()
    url = f"{F}callbacks/BKASH/"
    assert c.post(url, callback_body(p), format="json").status_code == 200
    again = c.post(url, callback_body(p), format="json")
    assert again.status_code == 200 and again.json()["status"] == "SUCCESS"
    invoice.refresh_from_db()
    assert Payment.objects.filter(invoice=invoice, status="SUCCESS").count() == 1
    assert Receipt.objects.count() == 1 and invoice.paid_total == invoice.total
    assert EventLog.objects.filter(code="payment.received").count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_callbacks_apply_the_payment_once(actor, invoice):
    p = start(actor, invoice)
    arm(p)
    results, errors = [], []

    def go():
        try:
            results.append(
                payments.handle_callback(channel="BKASH", body=callback_body(p), headers={}).status
            )
        except Exception as exc:  # pragma: no cover
            errors.append(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=go) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    invoice.refresh_from_db()
    assert not errors and set(results) == {"SUCCESS"}
    assert Receipt.objects.count() == 1 and invoice.paid_total == invoice.total
    assert AuditLog.objects.filter(action="PAYMENT", entity="finance.payment").count() == 1


def test_idempotency_key_replays_the_first_payment(actor, invoice):
    a = start(actor, invoice, idempotency_key="key-1")
    b = start(actor, invoice, idempotency_key="key-1")
    assert a.pk == b.pk and Payment.objects.count() == 1
    other = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    with pytest.raises(ConflictError):
        start(actor, other, idempotency_key="key-1")


# ------------------------------------------------------------------ query before paid; mismatches


def test_a_forged_or_unsigned_callback_changes_nothing(actor, invoice):
    p = start(actor, invoice)
    bad = {**callback_body(p), "sig": "0" * 64}
    r = api().post(f"{F}callbacks/BKASH/", bad, format="json")
    assert r.status_code == 422 and "PAYMENT_CALLBACK_INVALID" in str(r.json())
    p.refresh_from_db()
    invoice.refresh_from_db()
    assert p.status == "INITIATED" and invoice.status == InvoiceStatus.UNPAID


def test_a_valid_success_callback_is_not_enough_without_the_query(actor, invoice):
    """The provider's own server-side answer decides: here it still says PENDING."""
    p = start(actor, invoice)  # no checkout happened: the mock provider has no payment
    r = api().post(f"{F}callbacks/BKASH/", callback_body(p), format="json")
    assert r.status_code == 200
    p.refresh_from_db()
    invoice.refresh_from_db()
    assert p.status == "PENDING" and invoice.status == InvoiceStatus.UNPAID


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("amount", Decimal("1.00"), "AMOUNT_MISMATCH"),
        ("currency", "USD", "CURRENCY_MISMATCH"),
        ("merchant_ref", "PAY-0000-000000", "REFERENCE_MISMATCH"),
    ],
)
def test_amount_currency_or_reference_mismatch_fails_and_alerts(
    actor, invoice, monkeypatch, field, value, code
):
    p = start(actor, invoice)
    arm(p)
    real = MockGateway.query

    def lying(self, payment):
        result = real(self, payment)
        setattr(result, field, value)
        return result

    monkeypatch.setattr(MockGateway, "query", lying)
    r = payments.confirm_with_query(p.pk)
    invoice.refresh_from_db()
    assert r.status == "FAILED" and r.failure_code == code
    assert invoice.status == InvoiceStatus.UNPAID
    assert EventLog.objects.filter(code="payment.mismatch").exists()


def test_a_payment_after_the_invoice_was_paid_elsewhere_is_kept_for_refund(actor, invoice):
    p = start(actor, invoice)
    arm(p)
    # the counter takes the money first
    Payment.objects.filter(pk=p.pk).update(status="PENDING")
    invoices.mock_pay(actor=actor, invoice_id=invoice.pk)
    payments.confirm_with_query(p.pk)
    p.refresh_from_db()
    invoice.refresh_from_db()
    assert p.status == "SUCCESS" and p.failure_code == "OVERPAYMENT"
    assert invoice.paid_total == invoice.total  # not paid twice
    assert EventLog.objects.filter(code="payment.mismatch").exists()


# ------------------------------------------------------------------ counter and bank


def test_counter_cash_needs_the_exact_balance_and_makes_a_receipt(
    django_user_model, grant, invoice
):
    clerk = staff(
        django_user_model,
        grant,
        "payment.record_counter",
        "payment.record_dscc",
        "payment.record_police",
        "page.revenue",
    )
    c = api(clerk)
    wrong = c.post(
        f"{F}payments/counter/", {"invoice_id": str(invoice.pk), "amount": "1.00"}, format="json"
    )
    assert wrong.status_code == 422 and "PAYMENT_AMOUNT_MISMATCH" in str(wrong.json())
    ok = c.post(
        f"{F}payments/counter/",
        {"invoice_id": str(invoice.pk), "amount": str(invoice.balance), "reference": "R-77"},
        format="json",
    )
    assert ok.status_code == 201 and ok.json()["status"] == "SUCCESS"
    assert ok.json()["channel"] == "COUNTER" and ok.json()["reference"] == "R-77"
    assert ok.json()["receipt"]["receipt_no"].startswith("RCP-")
    nobody = staff(django_user_model, grant, "page.revenue")
    again = api(nobody).post(
        f"{F}payments/counter/", {"invoice_id": str(invoice.pk), "amount": "1"}, format="json"
    )
    assert again.status_code == 403


def test_a_bank_slip_waits_for_a_tax_officer(django_user_model, grant, invoice, actor):
    clerk = staff(
        django_user_model,
        grant,
        "payment.record_counter",
        "payment.record_dscc",
        "payment.record_police",
        "page.revenue",
    )
    officer = staff(
        django_user_model,
        grant,
        "payment.record_counter",
        "payment.record_dscc",
        "payment.record_police",
        "reconciliation.manage",
        "page.revenue",
    )
    body = {
        "invoice_id": str(invoice.pk),
        "bank_name": "Sonali Bank",
        "bank_branch": "Gulshan",
        "slip_no": "S-1001",
        "slip_date": date.today().isoformat(),
        "amount": str(invoice.balance),
    }
    made = api(clerk).post(f"{F}payments/bank-deposit/", body, format="json")
    assert made.status_code == 201 and made.json()["status"] == "PENDING"
    pid = made.json()["id"]
    invoice.refresh_from_db()
    assert invoice.status == InvoiceStatus.UNPAID  # nothing is paid yet
    dup = api(clerk).post(f"{F}payments/bank-deposit/", body, format="json")
    assert dup.status_code == 422  # one slip waiting, and the same slip cannot be used twice
    queue = api(officer).get(f"{F}payments/", {"awaiting_verification": "1"}).json()["results"]
    assert [r["id"] for r in queue] == [pid]
    assert (
        api(clerk).post(f"{F}payments/{pid}/verify/", {"approve": True}, format="json").status_code
        == 403
    )
    ok = api(officer).post(f"{F}payments/{pid}/verify/", {"approve": True}, format="json")
    invoice.refresh_from_db()
    assert ok.status_code == 200 and ok.json()["status"] == "SUCCESS"
    assert invoice.status == InvoiceStatus.PAID and ok.json()["receipt"]


def test_a_rejected_slip_fails_with_its_reason_and_can_be_corrected(
    django_user_model, grant, invoice
):
    clerk = staff(
        django_user_model,
        grant,
        "payment.record_counter",
        "payment.record_dscc",
        "payment.record_police",
        "page.revenue",
    )
    officer = staff(
        django_user_model,
        grant,
        "payment.record_counter",
        "payment.record_dscc",
        "payment.record_police",
        "reconciliation.manage",
        "page.revenue",
    )

    def submit(slip_no="X-9"):
        return payments.submit_bank_deposit(
            actor=clerk,
            invoice_id=invoice.pk,
            bank_name="Janata",
            bank_branch="",
            slip_no=slip_no,
            slip_date=date.today(),
            amount=invoice.balance,
        )

    p = submit()
    with pytest.raises(BusinessRuleError):  # a rejection needs a reason
        payments.verify_bank_deposit(actor=officer, payment_id=p.pk, approve=False)
    out = payments.verify_bank_deposit(
        actor=officer, payment_id=p.pk, approve=False, reason="slip not found at the bank"
    )
    invoice.refresh_from_db()
    assert out.status == "FAILED" and out.failure_code == "SLIP_REJECTED"
    assert invoice.status == InvoiceStatus.UNPAID
    assert submit().status == "PENDING"  # the same slip number can be submitted again, corrected


def test_nobody_verifies_the_slip_they_recorded_themselves(django_user_model, grant, invoice):
    both = staff(
        django_user_model,
        grant,
        "payment.record_counter",
        "payment.record_dscc",
        "payment.record_police",
        "reconciliation.manage",
        "page.revenue",
    )
    p = payments.submit_bank_deposit(
        actor=both,
        invoice_id=invoice.pk,
        bank_name="Janata",
        bank_branch="",
        slip_no="M-1",
        slip_date=date.today(),
        amount=invoice.balance,
    )
    with pytest.raises(BusinessRuleError) as e:
        payments.verify_bank_deposit(actor=both, payment_id=p.pk, approve=True)
    assert e.value.code == "BANK_SAME_PERSON"
    invoice.refresh_from_db()
    assert invoice.status == InvoiceStatus.UNPAID


def test_a_slip_image_must_be_a_file_the_recorder_uploaded(django_user_model, grant, invoice):
    from apps.core.models import File

    clerk = staff(
        django_user_model,
        grant,
        "payment.record_counter",
        "payment.record_dscc",
        "payment.record_police",
        "page.revenue",
    )
    other = django_user_model.objects.create_user(
        "o@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    foreign = File.objects.create(
        bucket="b", object_key="x/1.png", original_name="nid.png", mime_type="image/png",
        size_bytes=1, sha256="0" * 64, purpose="PERSON_DOC", uploaded_by=other,
    )  # fmt: skip
    with pytest.raises(BusinessRuleError) as e:
        payments.submit_bank_deposit(
            actor=clerk, invoice_id=invoice.pk, bank_name="B", bank_branch="", slip_no="F-1",
            slip_date=date.today(), amount=invoice.balance, slip_file_id=foreign.pk,
        )  # fmt: skip
    assert e.value.code == "FILE_NOT_FOUND" and not Payment.objects.exists()


# ------------------------------------------------------------------ reversal


def test_reversal_returns_the_invoice_to_unpaid_and_cancels_the_mushak(
    django_user_model, grant, invoice, actor
):
    seen = []
    invoices.register_reversed_hook(lambda inv: seen.append(inv.status))
    p = through_checkout(start(actor, invoice), "SUCCESS")
    assert Mushak63.objects.filter(invoice=invoice, status="ISSUED").exists()
    # W3.1: the one who reverses works for the payee of the invoice (a fitness fee: the treasury)
    boss = staff(
        django_user_model, grant, "payment.reverse", "page.revenue", "payment.record_police"
    )
    r = api(boss).post(f"{F}payments/{p.pk}/reverse/", {"reason": ""}, format="json")
    assert r.status_code in (400, 422)
    r = api(boss).post(
        f"{F}payments/{p.pk}/reverse/", {"reason": "paid twice by mistake"}, format="json"
    )
    invoice.refresh_from_db()
    assert r.status_code == 200 and r.json()["status"] == "REVERSED"
    assert (
        invoice.status == InvoiceStatus.UNPAID
        and invoice.paid_total == 0
        and invoice.paid_at is None
    )
    assert Mushak63.objects.get(invoice=invoice).status == "CANCELLED"
    assert (
        seen[-1] == InvoiceStatus.UNPAID
        and EventLog.objects.filter(code="payment.reversed").exists()
    )
    assert (
        api(boss)
        .post(f"{F}payments/{p.pk}/reverse/", {"reason": "again"}, format="json")
        .status_code
        == 422
    )
    noperm = staff(django_user_model, grant, "page.revenue")
    assert (
        api(noperm).post(f"{F}payments/{p.pk}/reverse/", {"reason": "x"}, format="json").status_code
        == 403
    )
    # the invoice can be paid again, with a fresh payment and a fresh serial
    again = through_checkout(start(actor, invoice, "NAGAD"), "SUCCESS")
    assert again.status == "SUCCESS" and Mushak63.objects.filter(invoice=invoice).count() == 1


# ------------------------------------------------------------------ receipts


def test_receipts_are_numbered_in_order_with_a_bangla_pdf_and_a_public_page(
    actor, invoice, _env, pdf_html
):
    from apps.person.tests.factories import make_person

    payer = make_person(actor, nid="19876543210987654", name_en="KARIM MIA")
    Invoice.objects.filter(pk=invoice.pk).update(payer_person=payer)
    invoice.refresh_from_db()
    p = through_checkout(start(actor, invoice), "SUCCESS")
    second = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    invoices.mock_pay(actor=actor, invoice_id=second.pk)
    numbers = list(Receipt.objects.order_by("issued_at").values_list("receipt_no", flat=True))
    year = timezone.localdate().year
    assert numbers == [f"RCP-{year}-000001", f"RCP-{year}-000002"]
    receipt = p.receipt
    receipt.refresh_from_db()
    assert receipt.file is not None
    text = " ".join(
        " ".join(page.extract_text().split())
        for page in PdfReader(io.BytesIO(_env[receipt.file.object_key])).pages
    )
    assert receipt.receipt_no in text and invoice.invoice_no in text
    page = pdf_html("receipt")
    assert "পরিশোধের রসিদ" in page and "টাকা মাত্র" in page and "৳" in page
    assert "Payment Receipt" not in page and "taka only" not in page.lower()  # ADR-X89
    assert "19876543210987654" in text.replace(" ", "")  # the payer's NID in full (ADR-X01)
    public = api().get(f"/api/v1/public/receipts/{receipt.token}/").json()
    assert public["status"] == "VALID" and public["amount"] == f"{p.amount:.2f}"
    assert set(public) == {
        "receipt_no", "issued_on", "amount", "currency", "channel", "invoice_no", "status",
        "payer_name_bn", "payer_name_en", "payee",
    }  # fmt: skip
    # ADR-X12: the payer's name in full; the page still never adds a NID or a mobile number
    assert public["payer_name_en"] == "KARIM MIA" and public["payer_name_bn"] == payer.name_bn
    assert "19876543210987654" not in str(public) and payer.mobile not in str(public)
    assert api().get("/api/v1/public/receipts/nope/").status_code == 404


def test_the_receipt_qr_opens_a_page_the_citizen_portal_actually_serves(actor, invoice, _env):
    """The QR on the receipt PDF opens the receipt page, so the link must be one the citizen
    portal serves (X9.1 H.4 (3), ADR-X73).

    The citizen SPA is mounted under ``/citizen`` (frontend/src/apps/citizen/main.tsx) and nginx
    proxies only ``^~ /citizen(/|$)`` to it — the bare ``/receipt/<token>`` 404s. The link used
    to be built from ``PUBLIC_BASE_URL`` alone, so every receipt PDF carried a dead link."""
    import segno

    from apps.finance import receipts

    url = receipts.verify_url("tok-123")
    assert url == "http://testserver/citizen/receipt/tok-123"

    # The QR is a matrix, not text, so the proof is that it is built from that very URL: a QR
    # of the old (dead) link is a different matrix.
    correct = segno.make(url, error="m").matrix
    wrong = segno.make("http://testserver/receipt/tok-123", error="m").matrix
    assert correct != wrong
    # and the QR the PDF carries is the one of that URL
    assert receipts._qr("tok-123") == segno.make(url, error="m").svg_data_uri(
        scale=3, border=1, dark="#000000", light="#ffffff", xmldecl=False
    )


def test_the_receipt_link_follows_the_citizen_origin_not_the_public_one(settings):
    """Two origins: the citizen portal may live on its own (W1.3, ADR-W-010). The receipt page
    is a page of the citizen portal, so its link uses the citizen origin (ADR-X73)."""
    from apps.finance import receipts

    settings.PUBLIC_BASE_URL = "http://public.test"
    settings.CITIZEN_BASE_URL = "http://citizen.test:8080"
    assert receipts.verify_url("tok") == "http://citizen.test:8080/citizen/receipt/tok"


def test_the_receipt_link_carries_the_public_page_its_qr_opens(
    django_user_model, grant, actor, invoice, _env
):
    """The receipt's own link hands out the **public** page its QR points at (X9.1 H.4 (3)).

    The PDF link (``url``) is a signed file link for the payer's download; the QR's page
    (``verify_url``) is the citizen portal's public receipt page, and it was reachable only
    through the QR matrix — so nobody but a QR scanner could open it. The link now carries it.
    """
    from apps.finance import receipts

    p = through_checkout(start(actor, invoice), "SUCCESS")
    receipt = p.receipt
    assert receipt is not None
    revenue = staff(django_user_model, grant, "page.revenue")
    body = api(revenue).get(f"/api/v1/finance/receipts/{receipt.pk}/pdf/").json()
    assert body["verify_url"] == receipts.verify_url(receipt.token)
    assert body["verify_url"].endswith(f"/citizen/receipt/{receipt.token}")
    # and it is the very page the summary answers for, with no login
    public = api().get(f"/api/v1/public/receipts/{receipt.token}/")
    assert public.status_code == 200
    assert public.json()["receipt_no"] == receipt.receipt_no


# ------------------------------------------------------------------ secrets


def test_scrub_masks_every_secret_looking_field():
    clean = scrub(
        {
            "amount": "10",
            "app_secret": "s3cret",
            "Authorization": "Bearer abc",
            "nested": {"store_passwd": "x", "id_token": "t", "ok": 1},
            "list": [{"signature": "sig", "n": 2}],
        }
    )
    assert (
        clean["amount"] == "10" and clean["app_secret"] == "***" and clean["Authorization"] == "***"
    )
    assert clean["nested"] == {"store_passwd": "***", "id_token": "***", "ok": 1}
    assert clean["list"] == [{"signature": "***", "n": 2}]


def test_no_secret_reaches_stored_payloads_or_api_responses(
    django_user_model, grant, actor, invoice, settings
):
    p = through_checkout(start(actor, invoice), "SUCCESS")
    p.refresh_from_db()
    stored = str(p.raw_request) + str(p.raw_response)
    assert "sig" not in {
        k for part in (p.raw_response or {}).values() if isinstance(part, dict) for k in part
    }
    assert settings.SECRET_KEY not in stored
    tax = staff(django_user_model, grant, "page.revenue", "reconciliation.manage")
    body = api(tax).get(f"{F}payments/{p.pk}/").content.decode()
    assert settings.SECRET_KEY not in body and "raw" in body
    plain = staff(django_user_model, grant, "page.revenue")
    assert (
        api(plain).get(f"{F}payments/{p.pk}/").json()["raw"] is None
    )  # raw payloads: tax officers only


# ------------------------------------------------------------------ gateways and channels


def test_real_channels_are_off_without_credentials_and_never_guess(settings):
    settings.PAYMENT_MODE = "live"
    assert available_online_channels() == []
    for channel in ONLINE:
        with pytest.raises(ChannelNotAvailable):
            get_gateway(channel)
    settings.PAYMENT_BKASH_ENABLED = True  # a switch without credentials is still off
    assert "BKASH" not in available_online_channels()
    for name in ("BASE_URL", "APP_KEY", "APP_SECRET", "USERNAME", "PASSWORD"):
        setattr(settings, f"PAYMENT_BKASH_{name}", "x")
    assert "BKASH" in available_online_channels()
    with pytest.raises(PaymentDocsRequired) as e:
        get_gateway("BKASH").initiate(
            None, amount=Decimal("1"), merchant_ref="r", return_url="u", cancel_url="u", payer=None
        )
    assert "TODO(PAYMENT-DOCS)" in str(e.value)


def test_rocket_is_hidden_unless_its_route_is_configured(settings):
    settings.PAYMENT_MODE = "live"
    settings.PAYMENT_ROCKET_ENABLED = True
    assert "ROCKET" not in available_online_channels()  # SSLCommerz (its default route) is off
    settings.PAYMENT_SSLCOMMERZ_ENABLED = True
    for name in ("BASE_URL", "STORE_ID", "STORE_PASSWORD"):
        setattr(settings, f"PAYMENT_SSLCOMMERZ_{name}", "x")
    assert {"SSLCOMMERZ", "ROCKET"} <= set(available_online_channels())


def test_a_disabled_channel_cannot_start_and_the_mock_page_is_mock_only(actor, invoice, settings):
    settings.PAYMENT_MODE = "live"
    with pytest.raises(BusinessRuleError) as e:
        start(actor, invoice, "BKASH")
    assert e.value.code == "PAYMENT_CHANNEL_UNAVAILABLE"
    settings.PAYMENT_MODE = "mock"
    p = start(actor, invoice)
    settings.PAYMENT_MODE = "live"
    assert api().get(urlparse(p.redirect_url).path).status_code == 404


def test_the_return_redirect_stays_on_our_own_host(actor, invoice):
    p = start(actor, invoice)
    Payment.objects.filter(pk=p.pk).update(return_url="https://evil.example/steal")
    page = urlparse(p.redirect_url).path
    back = api().post(page, {"outcome": "FAILED"})
    final = api().get(back["Location"])
    target = urlparse(final["Location"])
    assert target.netloc in ("", "testserver") and "evil" not in final["Location"]
    assert parse_qs(target.query)["payment"] == [p.payment_no]


# ------------------------------------------------------------------ citizen access


@pytest.fixture
def citizens(django_user_model, invoice, actor):
    from apps.person.tests.factories import make_person

    owner = make_person(actor)
    Invoice.objects.filter(pk=invoice.pk).update(payer_person=owner)
    mine = django_user_model.objects.create_user(
        "mine@example.com", None, user_type="CITIZEN", person=owner
    )
    other = django_user_model.objects.create_user("other@example.com", None, user_type="CITIZEN")
    return mine, other


def test_a_citizen_pays_follows_and_downloads_their_own_receipt_only(citizens, invoice):
    mine, other = citizens
    c = api(mine)
    chans = c.get("/api/v1/citizen/pay/channels/").json()
    assert chans["online"] == ONLINE + NEW_ONLINE and chans["bank_deposit"] is True
    assert [c["code"] for c in chans["channels"]] == [
        "BKASH", "EKPAY", "JANATA", "DHAKA_BANK", "BRAC", "MTB", "COMMUNITY", "SHIMANTO",
        "DBBL_NEXUS", "COUNTER", "PAY_ORDER",
    ]  # fmt: skip
    pay_url = f"/api/v1/citizen/invoices/{invoice.pk}/pay/"
    assert api(other).post(pay_url, {"channel": "BKASH"}, format="json").status_code == 404
    started = c.post(pay_url, {"channel": "BKASH"}, format="json", HTTP_IDEMPOTENCY_KEY="k-1")
    assert started.status_code == 201 and "redirect_url" in started.json()
    again = c.post(pay_url, {"channel": "BKASH"}, format="json", HTTP_IDEMPOTENCY_KEY="k-1")
    assert again.json()["payment_no"] == started.json()["payment_no"]
    no = started.json()["payment_no"]
    payment = Payment.objects.get(payment_no=no)
    through_checkout(payment, "SUCCESS")
    status = c.get(f"/api/v1/citizen/payments/{no}/").json()
    assert status["status"] == "SUCCESS" and status["receipt_id"]
    assert (
        c.get(f"/api/v1/citizen/payments/{no}/receipt/")
        .json()["url"]
        .startswith("https://files.test/")
    )
    assert api(other).get(f"/api/v1/citizen/payments/{no}/").status_code == 404
    assert api(other).get(f"/api/v1/citizen/payments/{no}/receipt/").status_code == 404
    assert [p["payment_no"] for p in c.get("/api/v1/citizen/payments/").json()] == [no]
    assert api(other).get("/api/v1/citizen/payments/").json() == []


def test_the_status_poll_resolves_a_payment_the_provider_has_already_settled(citizens, invoice):
    mine, _ = citizens
    p = start(mine, invoice)
    arm(p)
    got = api(mine).get(f"/api/v1/citizen/payments/{p.payment_no}/").json()
    assert got["status"] == "SUCCESS"


def test_a_citizen_bank_slip_goes_to_verification(citizens, invoice):
    mine, other = citizens
    body = {
        "bank_name": "Sonali",
        "slip_no": "C-1",
        "slip_date": date.today().isoformat(),
        "amount": str(invoice.balance),
    }
    url = f"/api/v1/citizen/invoices/{invoice.pk}/bank-deposit/"
    assert api(other).post(url, body, format="json").status_code == 404
    ok = api(mine).post(url, body, format="json")
    assert ok.status_code == 201 and ok.json()["status"] == "PENDING"


def test_the_old_mock_paths_now_leave_a_payment_and_receipt(actor, invoice):
    invoices.mock_pay(actor=actor, invoice_id=invoice.pk)
    p = Payment.objects.get(invoice=invoice)
    assert p.channel == "MOCK" and p.status == "SUCCESS" and p.receipt.receipt_no
    assert base64.b64encode(b"x")  # keeps the base64 import honest for the next test additions


# ------------------------------------------------------------------ review findings (P4.2)


def test_an_unauthenticated_return_hint_never_cancels_a_payment(actor, invoice):
    """Anyone can open the return URL with any ``outcome``: only the provider's query decides."""
    p = start(actor, invoice)
    c = api()
    for outcome in ("CANCELLED", "FAILED"):
        r = c.get(f"{F}return/BKASH/", {"ref": p.payment_no, "outcome": outcome, "txn": "x"})
        assert r.status_code == 302
    p.refresh_from_db()
    assert p.status == "PENDING" and p.failure_code == ""
    arm(p)  # the payer then really pays: it is applied, not lost
    payments.confirm_with_query(p.pk)
    p.refresh_from_db()
    assert p.status == "SUCCESS"


def test_a_late_success_on_a_payment_we_gave_up_on_is_recorded_and_alerted(
    actor, invoice, monkeypatch
):
    p = start(actor, invoice)
    Payment.objects.filter(pk=p.pk).update(created_at=timezone.now() - timedelta(minutes=90))
    payments.poll_pending()
    p.refresh_from_db()
    assert p.status == "CANCELLED" and p.failure_code == "EXPIRED"
    arm(p)  # the provider collected the money after all
    real = MockGateway.query

    def paid(self, payment):
        return real(self, payment)

    monkeypatch.setattr(MockGateway, "query", paid)
    stats = payments.poll_pending()
    p.refresh_from_db()
    invoice.refresh_from_db()
    assert stats["late"] == 1 and p.status == "SUCCESS" and p.failure_code == "LATE_SUCCESS"
    assert invoice.status == InvoiceStatus.PAID and Receipt.objects.filter(payment=p).exists()
    assert EventLog.objects.filter(code="payment.mismatch").exists()


def test_the_merchant_reference_is_required_in_the_providers_answer(actor, invoice, monkeypatch):
    p = start(actor, invoice)
    arm(p)
    real = MockGateway.query

    def silent(self, payment):
        result = real(self, payment)
        result.merchant_ref = ""
        return result

    monkeypatch.setattr(MockGateway, "query", silent)
    out = payments.confirm_with_query(p.pk)
    assert out.status == "FAILED" and out.failure_code == "REFERENCE_MISMATCH"


@pytest.mark.parametrize(
    "target",
    [
        "/\\evil.com",
        "//evil.com",
        "https://testserver.evil.com/x",
        "/ok\n//evil.com",
        "javascript:x",
    ],
)
def test_the_return_redirect_rejects_every_off_site_variant(actor, invoice, target):
    p = start(actor, invoice)
    Payment.objects.filter(pk=p.pk).update(return_url=target)
    back = api().post(urlparse(p.redirect_url).path, {"outcome": "FAILED"})
    location = api().get(back["Location"])["Location"]
    assert "evil" not in location and location.startswith("http://testserver/")


def test_an_own_host_relative_return_is_allowed(actor, invoice):
    p = start(actor, invoice)
    Payment.objects.filter(pk=p.pk).update(return_url="/citizen/payments/return")
    back = api().post(urlparse(p.redirect_url).path, {"outcome": "FAILED"})
    assert api().get(back["Location"])["Location"].startswith("/citizen/payments/return?payment=")


def test_a_stale_attempt_that_was_paid_is_kept_when_a_new_attempt_is_refused(actor, invoice):
    first = start(actor, invoice)
    arm(first)
    Payment.objects.filter(pk=first.pk).update(status="PENDING")
    with pytest.raises(BusinessRuleError) as e:
        start(actor, invoice, "NAGAD")
    assert e.value.code == "INVOICE_ALREADY_PAID"
    invoice.refresh_from_db()
    first.refresh_from_db()
    assert first.status == "SUCCESS" and invoice.status == InvoiceStatus.PAID  # not rolled back


@pytest.mark.django_db(transaction=True)
def test_concurrent_requests_with_one_idempotency_key_make_one_payment(actor, invoice):
    out, errors = [], []

    def go():
        try:
            out.append(start(actor, invoice, idempotency_key="race-1").pk)
        except Exception as exc:  # pragma: no cover
            errors.append(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=go) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and len(set(out)) == 1 and Payment.objects.count() == 1


def test_the_mock_gateway_exists_only_in_mock_mode_and_prod_refuses_it(settings):
    from integrations.payments import validate_payment_mode

    settings.PAYMENT_MODE = "live"
    with pytest.raises(ChannelNotAvailable):
        get_gateway("MOCK")
    with pytest.raises(ValueError):
        validate_payment_mode("mock", allow_mock=False)
    validate_payment_mode("mock", allow_mock=True)  # an explicit demo opt-in
    validate_payment_mode("live", allow_mock=False)
    with pytest.raises(ValueError):
        validate_payment_mode("sandbox", allow_mock=True)


def test_a_zone_scoped_user_cannot_see_or_act_on_payments_out_of_scope(
    django_user_model, grant, invoice, actor
):
    from apps.fleet.tests.factories import make_zone
    from apps.iam.enums import ScopeType

    p = through_checkout(start(actor, invoice), "SUCCESS")
    zone = make_zone("Z7", "ক", "KA")
    user = django_user_model.objects.create_user("z@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(
        user,
        "page.revenue",
        "payment.reverse",
        "payment.record_counter",
        "payment.record_dscc",
        "payment.record_police",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[zone.pk],
    )
    c = api(user)
    assert c.get(f"{F}payments/").json()["results"] == []
    assert c.get(f"{F}payments/{p.pk}/").status_code == 404
    assert c.post(f"{F}payments/{p.pk}/reverse/", {"reason": "x"}, format="json").status_code == 404
    assert c.post(f"{F}payments/{p.pk}/requery/").status_code in (403, 404)
    assert c.get(f"{F}receipts/{p.receipt.pk}/pdf/").status_code == 404


def test_a_citizen_with_no_linked_person_sees_no_payments(django_user_model, actor, invoice):
    p = through_checkout(start(actor, invoice), "SUCCESS")
    Payment.objects.filter(pk=p.pk).update(payer_person=None)
    loner = django_user_model.objects.create_user("loner@example.com", None, user_type="CITIZEN")
    c = api(loner)
    assert c.get("/api/v1/citizen/payments/").json() == []
    assert c.get(f"/api/v1/citizen/payments/{p.payment_no}/").status_code == 404


def test_scrub_covers_private_and_merchant_keys():
    clean = scrub(
        {"merchant_private_key": "k", "PG_PUBLIC_KEY": "k", "key": "k", "cert": "c", "ok": "1"}
    )
    assert clean == {
        "merchant_private_key": "***",
        "PG_PUBLIC_KEY": "***",
        "key": "***",
        "cert": "***",
        "ok": "1",
    }
