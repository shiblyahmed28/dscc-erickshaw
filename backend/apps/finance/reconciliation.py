"""Statement reconciliation (W3.2): a channel's statement against the payments we recorded.

The statement is a CSV with the columns ``txn_id, amount, date, reference`` (Bangla digits are read
as digits). Real provider formats come with merchant onboarding (phase I); until then a mock
generator makes a statement from our own payments. Matching: the provider's transaction id first
(amount must agree), then the payment or invoice number in ``reference`` with the same amount on
the same or the next/previous day. What does not match is queued as an exception and is resolved by
linking a payment or by explaining it; a batch is RECONCILED when nothing is left unresolved."""

import csv
import hashlib
import io
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from . import payees
from .enums import LineResolution, LineStatus, PayChannel, PaymentStatus, ReconStatus
from .models import Payment, ReconBatch, ReconLine

REQUIRED = ("txn_id", "amount", "date")
MAX_ROWS = 5000
TXN_MAX = 100
_BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
UNRESOLVED = (
    LineStatus.MISSING_IN_SYSTEM,
    LineStatus.MISSING_IN_STATEMENT,
    LineStatus.AMOUNT_MISMATCH,
    LineStatus.DUPLICATE_IN_STATEMENT,
)


def _invalid(row: int | None = None) -> BusinessRuleError:
    return BusinessRuleError.from_code(
        "STATEMENT_INVALID", data={"row": row} if row is not None else None
    )


def parse_statement(content: bytes) -> list[dict[str, Any]]:
    """The rows of a statement CSV; a missing column or an unreadable row refuses the whole file
    (with the row number), so a half-read statement is never matched."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise _invalid() from exc
    reader = csv.DictReader(io.StringIO(text))
    names = {(n or "").strip().lower(): n for n in (reader.fieldnames or [])}
    if not all(col in names for col in REQUIRED):
        raise _invalid()
    rows: list[dict[str, Any]] = []
    for no, raw in enumerate(reader, start=2):  # row 1 is the header
        if not any((v or "").strip() for v in raw.values()):
            continue
        try:
            amount = Decimal(
                (raw[names["amount"]] or "").translate(_BN).replace(",", "").strip()
            ).quantize(Decimal("0.01"))
            day = datetime.strptime(
                (raw[names["date"]] or "").translate(_BN).strip(), "%Y-%m-%d"
            ).date()
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise _invalid(no) from exc
        txn = (raw[names["txn_id"]] or "").strip()
        if not txn or len(txn) > TXN_MAX or amount <= 0 or len(rows) >= MAX_ROWS:
            raise _invalid(no)
        ref = (raw[names["reference"]] or "").strip() if "reference" in names else ""
        rows.append(
            {"row_no": no - 1, "txn_id": txn, "amount": amount, "day": day, "reference": ref}
        )
    if not rows:
        raise _invalid()
    return rows


def _local_day(value: datetime | None) -> date | None:
    return timezone.localtime(value).date() if value else None


def _match(
    row: dict[str, Any],
    pool: list[Payment],
    by_txn: dict[str, Payment],
    taken: set[Any],
) -> tuple[Payment | None, LineStatus]:
    """The payment a statement row belongs to and how: txn id first, then the reference. A
    payment already matched to an earlier row is not offered again."""
    p = by_txn.get(row["txn_id"])
    if p is not None and p.pk not in taken:
        same = Decimal(p.amount) == row["amount"]
        return p, LineStatus.MATCHED if same else LineStatus.AMOUNT_MISMATCH
    if row["reference"]:
        for p in pool:
            if p.pk in taken:
                continue
            near = _local_day(p.paid_at)
            if (
                row["reference"] in (p.payment_no, p.invoice.invoice_no)
                and Decimal(p.amount) == row["amount"]
                and near is not None
                and abs((near - row["day"]).days) <= 1
            ):
                return p, LineStatus.MATCHED
    return None, LineStatus.MISSING_IN_SYSTEM


@transaction.atomic
def import_statement(
    *,
    actor: Any,
    channel: str,
    statement_date: date,
    content: bytes,
    file_id: Any = None,
    request: Any = None,
) -> ReconBatch:
    """Read a statement and match it; returns the batch with its lines."""
    if channel not in PayChannel.values:
        raise BusinessRuleError.from_code("CHANNEL_UNKNOWN")
    rows = parse_statement(content)
    org_id: Any = getattr(actor, "organisation_id", None)
    digest = hashlib.sha256(
        "\n".join(
            sorted(f"{r['txn_id']}|{r['amount']}|{r['day']}|{r['reference']}" for r in rows)
        ).encode()
    ).hexdigest()
    if ReconBatch.objects.filter(
        channel=channel, organisation__pk=org_id, content_hash=digest
    ).exists():
        raise BusinessRuleError.from_code("RECON_ALREADY_IMPORTED")
    pool = list(
        Payment.objects.select_related("invoice__payee")
        .filter(channel=channel, status=PaymentStatus.SUCCESS)
        .filter(
            paid_at__date__gte=statement_date - timedelta(days=1),
            paid_at__date__lte=statement_date + timedelta(days=1),
        )
    )
    # the operator reconciles the money of the payees they work for; one statement may also carry
    # another payee's payments (the fitness fee is the treasury's), which are known but not theirs
    mine = {p.pk for p in pool if payees.may_record(actor, p.invoice.payee)}
    others = [p for p in pool if p.pk not in mine]
    pool = [p for p in pool if p.pk in mine]
    others_by_txn = {p.gateway_txn_id: p for p in others if p.gateway_txn_id}
    others_taken: set[Any] = set()
    batch = ReconBatch(
        channel=channel,
        statement_date=statement_date,
        file_id=file_id,
        organisation_id=org_id,
        content_hash=digest,
    )
    batch.stamp(actor)
    batch.save()
    seen: set[str] = set()
    matched_ids: set[Any] = set()
    lines: list[ReconLine] = []
    by_txn = {p.gateway_txn_id: p for p in pool if p.gateway_txn_id}
    for row in rows:
        payment: Payment | None
        status: LineStatus
        if row["txn_id"] in seen:
            status, payment = LineStatus.DUPLICATE_IN_STATEMENT, None
        else:
            seen.add(row["txn_id"])
            payment, status = _match(row, pool, by_txn, matched_ids)
            if payment is not None:
                matched_ids.add(payment.pk)
            else:
                theirs, _status = _match(row, others, others_by_txn, others_taken)
                if theirs is not None:
                    others_taken.add(theirs.pk)
                    status = LineStatus.OTHER_PAYEE
        lines.append(
            ReconLine(
                batch=batch,
                row_no=row["row_no"],
                txn_id=row["txn_id"],
                amount=row["amount"],
                reference=row["reference"][:100],
                status=status,
                payment=payment,
            )
        )
    for p in pool:  # our payments of that day that the statement does not list
        if p.pk not in matched_ids and _local_day(p.paid_at) == statement_date:
            lines.append(
                ReconLine(
                    batch=batch,
                    row_no=0,
                    txn_id=p.gateway_txn_id or "",
                    amount=p.amount,
                    reference=p.payment_no,
                    status=LineStatus.MISSING_IN_STATEMENT,
                    payment=p,
                )
            )
    for line in lines:
        line.stamp(actor)
    ReconLine.objects.bulk_create(lines)
    batch.line_count = len(lines)
    if not any(line.status in UNRESOLVED for line in lines):
        batch.status, batch.closed_at = ReconStatus.RECONCILED, timezone.now()
    batch.save(update_fields=["line_count", "status", "closed_at", "updated_at"])
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="finance.recon_batch",
        entity_id=batch.pk,
        after={"channel": channel, "date": str(statement_date), "lines": len(lines)},
        request=request,
    )
    return batch


def can_see(user: Any, batch: ReconBatch) -> bool:
    """A statement belongs to the organisation that imported it; the super admin sees all."""
    from apps.iam.selectors import is_super_admin

    return is_super_admin(user) or batch.organisation_id == getattr(user, "organisation_id", None)


def visible_batches(user: Any) -> Any:
    from apps.iam.selectors import is_super_admin

    qs = ReconBatch.objects.all()
    return qs if is_super_admin(user) else qs.filter(organisation_id=user.organisation_id or "")


def counts(batch: ReconBatch) -> dict[str, int]:
    out: dict[str, int] = {}
    for status in batch.lines.values_list("status", flat=True):
        out[status] = out.get(status, 0) + 1
    return out


def unresolved(batch: ReconBatch) -> int:
    return batch.lines.filter(status__in=UNRESOLVED, resolution=LineResolution.NONE).count()


@transaction.atomic
def resolve_line(
    *,
    actor: Any,
    line_id: Any,
    action: str,
    payment_id: Any = None,
    payment_no: str = "",
    note: str = "",
    request: Any = None,
) -> ReconLine:
    """Resolve one exception: ``link`` it to a payment of that channel, or ``explain`` it."""
    line = ReconLine.objects.select_for_update().select_related("batch").get(pk=line_id)
    if not can_see(actor, line.batch):
        raise BusinessRuleError.from_code("RECON_LINK_INVALID")
    if line.status == LineStatus.MATCHED or line.resolution != LineResolution.NONE:
        raise BusinessRuleError.from_code("RECON_LINE_RESOLVED")
    before = {"status": line.status, "resolution": line.resolution}
    if action == "link":
        # only an exception that has no payment yet (or the wrong one) can be linked
        if line.status not in (LineStatus.MISSING_IN_SYSTEM, LineStatus.AMOUNT_MISMATCH):
            raise BusinessRuleError.from_code("RECON_LINK_INVALID")
        payment = (
            Payment.objects.select_related("invoice__payee")
            .filter(channel=line.batch.channel, status=PaymentStatus.SUCCESS)
            .filter(Q(pk=payment_id) if payment_id else Q(payment_no=payment_no.strip().upper()))
            .first()
        )
        in_use = (
            payment is not None
            and ReconLine.objects.filter(payment=payment)
            .filter(Q(status=LineStatus.MATCHED) | Q(resolution=LineResolution.LINKED))
            .exclude(pk=line.pk)
            .exists()
        )
        if payment is None or in_use or not payees.may_record(actor, payment.invoice.payee):
            raise BusinessRuleError.from_code("RECON_LINK_INVALID")
        if Decimal(payment.amount) != Decimal(line.amount) and not note.strip():
            raise BusinessRuleError.from_code("REASON_REQUIRED")
        line.payment, line.resolution = payment, LineResolution.LINKED
    elif action == "explain":
        if not note.strip():
            raise BusinessRuleError.from_code("REASON_REQUIRED")
        line.resolution = LineResolution.EXPLAINED
    else:
        raise BusinessRuleError.from_code("validation")
    line.note = note.strip()[:300]
    line.resolved_by, line.resolved_at = actor, timezone.now()
    line.stamp(actor)
    line.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="finance.recon_line",
        entity_id=line.pk,
        before=before,
        after={"resolution": line.resolution, "txn_id": line.txn_id},
        request=request,
    )
    batch = line.batch
    if batch.status == ReconStatus.OPEN and unresolved(batch) == 0:
        batch.status, batch.closed_at = ReconStatus.RECONCILED, timezone.now()
        batch.save(update_fields=["status", "closed_at", "updated_at"])
    return line


def mock_statement(channel: str, day: date) -> str:
    """A statement CSV made from our own SUCCESS payments of ``channel`` on ``day``, with two
    deliberate exceptions for demos and tests: the first payment's amount is 10 taka off, and a
    transaction we do not know is added."""
    pool = list(
        Payment.objects.filter(channel=channel, status=PaymentStatus.SUCCESS).order_by("paid_at")
    )
    pool = [p for p in pool if _local_day(p.paid_at) == day]
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["txn_id", "amount", "date", "reference"])
    for i, p in enumerate(pool):
        amount = Decimal(p.amount) + (Decimal("10.00") if i == 0 else Decimal("0"))
        writer.writerow(
            [p.gateway_txn_id or p.payment_no, f"{amount:.2f}", day.isoformat(), p.payment_no]
        )
    writer.writerow(
        [f"UNKNOWN-{channel}-{day:%Y%m%d}", "250.00", day.isoformat(), "no such payment"]
    )
    return out.getvalue()
