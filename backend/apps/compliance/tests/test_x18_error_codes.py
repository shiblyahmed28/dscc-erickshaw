"""G-018: every refusal of the inspection services has a test that fails if the check is removed."""

from datetime import date
from types import SimpleNamespace

import pytest

from apps.compliance import documents, selectors, services
from apps.compliance.models import Checklist, InspectionCentre
from apps.core.tests.refusals import refused

pytestmark = pytest.mark.django_db


def test_an_inspection_needs_a_checklist_and_a_centre(monkeypatch):
    monkeypatch.setattr(selectors, "current_checklist", lambda: None)
    refused("INSPECTION_NO_CHECKLIST", services.start_inspection, actor=None, vehicle=None)
    monkeypatch.setattr(selectors, "current_checklist", lambda: SimpleNamespace())
    InspectionCentre.objects.update(is_active=False)
    refused("INSPECTION_NO_CENTRE", services.start_inspection, actor=None, vehicle=None)


def test_a_checklist_version_is_published_once():
    Checklist.objects.create(version="G018", effective_from=date(2026, 1, 1))
    items = [{"code": c, "name_bn": "ক", "name_en": "a"} for c in documents.FORM4_ITEM_CODES]
    refused(
        "CHECKLIST_VERSION_EXISTS",
        services.create_checklist_version,
        actor=None,
        version="G018",
        effective_from=date(2027, 1, 1),
        items=items,
    )
