"""Gap-free, concurrency-safe business numbers (DATABASE.md §11, AGENTS.md §5.5).

``next_number`` must run inside the caller's ``transaction.atomic()``: the sequence row is locked
with ``SELECT ... FOR UPDATE`` until that transaction ends, so concurrent callers queue up, numbers
are consecutive, and a rolled-back transaction gives its number back (nothing is skipped or reused).
"""

from django.db import IntegrityError, connection, transaction

from .exceptions import BusinessRuleError
from .models import NumberSequence

_ATTEMPTS = 5


def next_value(key: str) -> int:
    """Take the next integer of the series ``key`` (the series is created on first use)."""
    if not connection.in_atomic_block:
        raise RuntimeError("numbering must be called inside transaction.atomic()")
    for _ in range(_ATTEMPTS):
        try:
            seq = NumberSequence.objects.select_for_update().get(key=key)
        except NumberSequence.DoesNotExist:
            try:
                with (
                    transaction.atomic()
                ):  # savepoint: a lost race must not poison the caller's transaction
                    NumberSequence.objects.create(key=key, next_value=1)
            except IntegrityError:
                pass  # another transaction created it first: lock and read it on the next loop
            continue
        value = seq.next_value
        seq.next_value = value + 1
        seq.save(update_fields=["next_value", "updated_at"])
        return value
    raise BusinessRuleError.from_code("SEQUENCE_ERROR", data={"key": key})


def next_number(key: str, *, fmt: str) -> str:
    """Next number of series ``key`` rendered with ``fmt``, e.g. ``"APP-2026-{n:06d}"``. A
    ``{city}`` in ``fmt`` is the city code (setting ``CITY_CODE``, X2.5), so
    ``"{city}-ER-2026-{n:06d}"`` gives ``DSCC-ER-2026-000001``. Only new numbers take a changed
    code; numbers already issued keep theirs."""
    from .city import get_city

    return fmt.format(n=next_value(key), city=get_city().code)


def _yearly(prefix: str, label: str, year: int) -> str:
    return next_number(f"{prefix}-{year}", fmt=f"{label}-{year}-{{n:06d}}")


# One helper per DATABASE.md §11 row. Plate rendering (Bangla digits) is P3.4.
def application_no(year: int) -> str:
    return _yearly("APP", "APP", year)


def request_no(prefix: str, year: int) -> str:
    """W5.1: every kind of request has its own series, e.g. ``TRF-2026-000001``."""
    return _yearly(prefix, prefix, year)


def registration_no(year: int) -> str:
    return _yearly("REG", "{city}-ER", year)


def owner_no(year: int) -> str:
    return _yearly("OWN", "OWN", year)


def driver_no(year: int) -> str:
    return _yearly("DRV", "{city}-DRV", year)


def fitness_cert_no(year: int) -> str:
    return _yearly("FIT", "FIT", year)


def inspection_no(year: int) -> str:
    return _yearly("INS", "INS", year)


def invoice_no(year: int) -> str:
    return _yearly("INV", "INV", year)


def payment_no(year: int) -> str:
    return _yearly("PAY", "PAY", year)


def chassis_batch_no(year: int) -> str:
    return _yearly("CHB", "CHB", year)


def refund_no(year: int) -> str:
    return _yearly("REF", "REF", year)


def receipt_no(year: int) -> str:
    return _yearly("RCP", "RCP", year)


def blue_book_no(year: int) -> str:
    return _yearly("BB", "BB", year)


def case_no(year: int) -> str:
    return _yearly("CASE", "CASE", year)


def accident_no(year: int) -> str:
    return _yearly("ACC", "ACC", year)


def appeal_no(year: int) -> str:
    return _yearly("APL", "APL", year)


def garage_no() -> str:
    return next_number("GAR", fmt="GAR-{n:06d}")


def driver_licence_no(year: int) -> str:
    """The driver licence number: ``DL-YYYY-NNNNNN``."""
    return _yearly("DL", "DL", year)
