import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connections, transaction

from apps.core import numbering
from apps.core.exceptions import BusinessRuleError
from apps.core.models import NumberSequence


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("helper", "expected"),
    [
        (numbering.application_no, "APP-2026-000001"),
        (numbering.registration_no, "DSCC-ER-2026-000001"),
        (numbering.owner_no, "OWN-2026-000001"),
        (numbering.driver_no, "DSCC-DRV-2026-000001"),
        (numbering.fitness_cert_no, "FIT-2026-000001"),
        (numbering.inspection_no, "INS-2026-000001"),
        (numbering.invoice_no, "INV-2026-000001"),
        (numbering.payment_no, "PAY-2026-000001"),
        (numbering.receipt_no, "RCP-2026-000001"),
        (numbering.blue_book_no, "BB-2026-000001"),
        (numbering.case_no, "CASE-2026-000001"),
        (numbering.appeal_no, "APL-2026-000001"),
        (numbering.complaint_no, "CMP-2026-000001"),
    ],
)
def test_every_format_helper_matches_database_md(helper, expected):
    assert helper(2026) == expected
    assert helper(2026).endswith("000002")  # second call continues the same series
    assert helper(2027).endswith("2027-000001")  # a new year starts a new series


@pytest.mark.django_db
def test_garage_number_has_no_year():
    assert numbering.garage_no() == "GAR-000001"
    assert numbering.garage_no() == "GAR-000002"


@pytest.mark.django_db
def test_plate_serial_is_per_area_and_never_reused():
    assert [numbering.plate_serial("KA") for _ in range(3)] == [1, 2, 3]
    assert numbering.plate_serial("KHA") == 1
    assert NumberSequence.objects.get(key="PLATE-KA").next_value == 4


@pytest.mark.django_db
def test_new_key_is_created_on_first_use():
    assert not NumberSequence.objects.filter(key="TEST-2026").exists()
    assert numbering.next_number("TEST-2026", fmt="T-{n:04d}") == "T-0001"
    assert NumberSequence.objects.get(key="TEST-2026").next_value == 2


@pytest.mark.django_db
def test_rolled_back_transaction_gives_its_number_back():
    class Boom(Exception):
        pass

    numbering.next_value("ROLL")  # 1
    with pytest.raises(Boom), transaction.atomic():
        assert numbering.next_value("ROLL") == 2
        raise Boom
    assert numbering.next_value("ROLL") == 2  # no gap, no reuse of a committed number


@pytest.mark.django_db(transaction=True)
def test_requires_an_open_transaction():
    with pytest.raises(RuntimeError, match="atomic"):
        numbering.next_value("X")  # autocommit mode: no lock could be held until the caller commits
    with transaction.atomic():
        assert numbering.next_value("X") == 1


@pytest.mark.django_db
def test_gives_up_with_a_business_error_if_the_row_never_appears(monkeypatch):
    # simulate a pathological race: the row is never readable
    monkeypatch.setattr(numbering, "_ATTEMPTS", 2)
    monkeypatch.setattr(
        numbering.NumberSequence.objects.__class__, "select_for_update", lambda self: self.none()
    )
    with pytest.raises(BusinessRuleError) as exc:
        numbering.next_value("NEVER")
    assert exc.value.code == "SEQUENCE_ERROR"


@pytest.mark.django_db(transaction=True)
def test_fifty_parallel_callers_get_unique_consecutive_numbers():
    start = threading.Barrier(50)

    def worker() -> str:
        try:
            start.wait()
            with transaction.atomic():
                return numbering.next_number("TEST-2026", fmt="TEST-2026-{n:06d}")
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=50) as pool:
        results = [f.result() for f in [pool.submit(worker) for _ in range(50)]]

    assert len(set(results)) == 50
    assert sorted(results) == [f"TEST-2026-{n:06d}" for n in range(1, 51)]  # consecutive, no gaps
    assert NumberSequence.objects.get(key="TEST-2026").next_value == 51
