# ruff: noqa: F811
"""G-018: every refusal of the person services has a test that fails if the check is removed."""

from types import SimpleNamespace

import pytest

from apps.core.tests.refusals import refused
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)
from apps.person import licences, services, views
from apps.person.tests.factories import make_person
from apps.workflow.enums import ApplicationKind, ApplicationState, ApplicationType
from apps.workflow.models import Application

pytestmark = pytest.mark.django_db


def test_a_nid_check_needs_a_nid():
    refused("NID_CHECK_NEEDS_NID", services.check_values, nid="  ", fields={})


def test_a_missing_paper_is_named(monkeypatch):
    monkeypatch.setattr(licences, "_required_items", lambda: ["PHOTO"])
    monkeypatch.setattr(licences, "_satisfied", lambda *a: False)
    refused("REQUIRED_ITEM_MISSING", licences._check_required_items, None, None, {})


def test_a_person_without_a_driver_profile_has_no_licence_pdf(monkeypatch):
    view = views.DriverViewSet()
    monkeypatch.setattr(view, "get_object", lambda: SimpleNamespace(driver_profile=None))
    refused("DRIVER_PROFILE_NOT_FOUND", view.licence_pdf, None, "x")


def test_a_second_driver_card_is_not_applied_for_while_one_is_valid(monkeypatch, make_actor):
    """The driver card is retired (X6.3); the check stays for as long as the code does."""
    actor = make_actor("dscc_admin")
    person = make_person(actor)
    monkeypatch.setattr(licences, "RETIRED_TYPES", ())
    for name in ("_require_driver_profile", "assert_driver_eligible", "_check_required_items"):
        monkeypatch.setattr(licences, name, lambda *a, **k: None)
    monkeypatch.setattr(licences, "_uploads", lambda *a: {})
    monkeypatch.setattr(licences, "_unexpired_licence", lambda *a: object())
    refused(
        "ACTIVE_LICENCE_EXISTS",
        licences.apply_driver_licence,
        actor=actor,
        person=person,
    )


def test_a_licence_is_issued_only_for_an_approved_application():
    app = Application.objects.create(
        type=ApplicationType.DRIVER_CARD,
        kind=ApplicationKind.DRIVER_LICENCE,
        state=ApplicationState.DRAFT,
    )
    refused(
        "APPLICATION_NOT_APPROVED",
        licences.issue_driver_licence,
        application_id=app.pk,
        actor=None,
    )
