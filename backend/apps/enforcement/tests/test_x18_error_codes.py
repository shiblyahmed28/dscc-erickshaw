"""G-018: every refusal of the enforcement services fails a test if the check is removed."""

import uuid
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from apps.core.tests.refusals import refused
from apps.enforcement import idempotency, offences, services
from apps.finance.enums import InvoiceStatus

pytestmark = pytest.mark.django_db


def test_an_unknown_police_division_is_refused():
    refused("POLICE_DIVISION_UNKNOWN", services.require_area, None, "case.manage", uuid.uuid4())


def test_an_idempotency_key_is_not_reused_for_another_request():
    request = SimpleNamespace(META={"HTTP_IDEMPOTENCY_KEY": "g018"}, user=SimpleNamespace(pk=1))
    idempotency.run_once(request, "case", {"a": 1}, lambda: SimpleNamespace(pk=1), lambda i: None)
    refused(
        "IDEMPOTENCY_CONFLICT",
        idempotency.run_once,
        request,
        "case",
        {"a": 2},
        lambda: None,
        lambda i: None,
    )


def test_an_offence_code_is_used_once(monkeypatch):
    monkeypatch.setattr(offences, "_require_manage", lambda actor: None)
    data: dict[str, Any] = {"actor": None, "offence_code": "G018", "title_bn": "ক", "title_en": "A"}
    offences.create_offence(**data, fine_amount="100")
    refused("OFFENCE_CODE_TAKEN", offences.create_offence, **data, fine_amount="100")


def test_a_paid_fine_cannot_be_withdrawn(monkeypatch):
    invoice = SimpleNamespace(status=InvoiceStatus.PAID, total=Decimal("500"))
    monkeypatch.setattr(services, "_require_permission", lambda *a: None)
    monkeypatch.setattr(services, "_lock", lambda case: (case, invoice))
    monkeypatch.setattr(services, "_net_paid", lambda i: Decimal("500"))
    refused("CASE_FINE_PAID", services.withdraw_case, case=None, actor=None)
