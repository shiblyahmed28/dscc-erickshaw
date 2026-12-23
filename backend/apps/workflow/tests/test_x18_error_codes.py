# ruff: noqa: F811
"""G-018: every refusal of the workflow services has a test that fails if the check is removed."""

import uuid
from types import SimpleNamespace

import pytest
from rest_framework.test import APIClient

from apps.core.tests.refusals import refused
from apps.finance.enums import InvoiceStatus
from apps.fleet import documents
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.fleet.tests.factories import make_row_vehicle
from apps.licensing import application_issue
from apps.workflow import (
    appeals,
    approval_policies,
    approvals,
    billing,
    card_print,
    engine,
    forms,
    issuance,
    licence_views,
    plate_print,
    renewals,
    service_requests,
    views,
)
from apps.workflow.models import Application
from apps.workflow.tests.test_appeals import case, file  # noqa: F401
from apps.workflow.tests.test_card_print import photo  # noqa: F401
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_plate_print import issued, signatory_set  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("code", "decision", "note"),
    [("APPEAL_DECISION_INVALID", "MAYBE", "x"), ("APPEAL_NOTE_REQUIRED", "UPHELD", "  ")],
)
def test_an_appeal_decision_needs_a_known_outcome_and_a_note(code, decision, note):
    refused(code, appeals.decide_appeal, actor=None, appeal=None, decision=decision, note=note)


def test_only_a_rejected_or_failed_application_is_appealed_or_reopened(world):
    draft = world.draft("NEW")
    refused(
        "APPEAL_NOT_REJECTED",
        appeals.file_appeal,
        actor=world.actor,
        application=draft,
        grounds="x",
    )
    refused(
        "APPLICATION_NOT_FAILED",
        approvals.reopen_inspection,
        actor=world.actor,
        application=draft,
    )


def test_an_undecided_appeal_has_no_letter(case, django_user_model):
    appeal, _ = file(case, django_user_model)
    refused("APPEAL_NOT_OPEN", appeals.generate_letter, appeal.pk)


def test_questions_answers_and_returns_need_words():
    refused(
        "CLARIFICATION_ANSWER_REQUIRED",
        approvals.answer_clarification,
        actor=None,
        clarification=None,
        answer=" ",
    )
    refused(
        "CLARIFY_QUESTION_REQUIRED",
        approvals.request_clarification,
        actor=None,
        task=None,
        question=" ",
    )
    refused(
        "RETURN_REASON_REQUIRED",
        approvals.return_for_correction,
        actor=None,
        task=None,
        reason=" ",
    )


def test_a_service_request_must_say_what_changes():
    refused("DRIVER_CHANGE_ACTION_REQUIRED", service_requests._driver_change_body, {}, None)
    refused(
        "DRIVER_CHANGE_DRIVER_AND_SHIFT_REQUIRED",
        service_requests._driver_change_body,
        {"action": "ADD"},
        None,
    )
    refused(
        "DRIVER_CHANGE_DRIVER_REQUIRED",
        service_requests._driver_change_body,
        {"action": "REMOVE"},
        None,
    )
    refused("OWNER_CHANGE_NOTHING_TO_CHANGE", service_requests._owner_change_body, {}, None)
    refused("VEHICLE_CHANGE_NOTHING_TO_CHANGE", service_requests._vehicle_change_body, {})


def test_a_vehicle_without_an_owner_cannot_be_transferred(world):
    vehicle = make_row_vehicle()
    refused(
        "OWNERSHIP_NOT_FOUND",
        fleet_services.transfer_ownership,
        actor=world.actor,
        vehicle=vehicle,
        new_owner_id=uuid.uuid4(),
    )


def test_a_policy_needs_valid_steps_and_a_zone_that_exists(monkeypatch):
    refused("POLICY_INVALID", approval_policies._issues, [], "NEW_REGISTRATION")
    monkeypatch.setattr(approval_policies, "_issues", lambda *a: None)
    refused(
        "POLICY_NOT_FOUND",
        approval_policies.create_policy,
        actor=None,
        data={"steps": [], "application_type": "NEW_REGISTRATION", "op_zone": uuid.uuid4()},
    )


@pytest.mark.parametrize(
    ("code", "invoice_status", "call"),
    [
        ("FORM_ALREADY_BOUGHT", InvoiceStatus.PAID, "sell"),
        ("FORM_FEE_NOT_PAID", InvoiceStatus.UNPAID, "retry"),
    ],
)
def test_the_form_fee_is_taken_once_and_before_the_number(
    world, monkeypatch, code, invoice_status, call
):
    draft = world.unbought("NEW")
    Application.objects.filter(pk=draft.pk).update(state="DRAFT")
    draft.refresh_from_db()
    monkeypatch.setattr(billing, "form_invoice", lambda app: SimpleNamespace(status=invoice_status))
    if call == "sell":
        refused(code, forms.sell_at_counter, actor=world.actor, application=draft, method="CASH")
    else:
        refused(code, forms.retry_number, actor=world.actor, application=draft)


def test_only_a_rejected_application_has_a_rejection_letter_to_remake(monkeypatch):
    view = views.ApplicationViewSet()
    monkeypatch.setattr(view, "get_object", lambda: SimpleNamespace(state="DRAFT"))
    refused("LETTER_NOT_REJECTED", view.regenerate_rejection_letter, None, "x")


def test_a_licence_nothing_can_issue_is_refused_before_any_fee(django_user_model, monkeypatch):
    from apps.person.tests.factories import make_person

    operator = django_user_model.objects.create_user("g018-op@dscc.local", user_type="STAFF")
    owner = make_person(operator)
    user = django_user_model.objects.create_user(
        "g018-citizen@example.com", None, user_type="CITIZEN", person=owner
    )
    monkeypatch.setattr(application_issue, "ready_for", lambda kind: False)
    client = APIClient()
    client.force_authenticate(user)
    answer = client.post(
        "/api/v1/citizen/licence-applications/",
        {"type": licence_views.CITIZEN_TYPES[0]},
        format="json",
    )
    assert answer.status_code == 422
    assert answer.json()["code"] == "LICENCE_TYPE_NOT_OPEN"
    assert not Application.objects.filter(applicant_person=owner).exists()


# ------------------------------------------------------------------ an issued registration


def reissue(reg):
    """The application as it stood just before issue (tests may set states directly)."""
    Application.objects.filter(pk=reg.application_id).update(
        registration_id=None, state="REGISTERED"
    )
    return reg.application_id


def test_a_vehicle_is_registered_once_and_needs_an_owner(issued, monkeypatch):
    app_id = reissue(issued)
    monkeypatch.setattr(issuance.gates, "garage_approved", lambda app: True)
    refused("ISSUANCE_ALREADY_REGISTERED", issuance.issue_registration, application_id=app_id)
    type(issued).objects.filter(pk=issued.pk).update(status="CANCELLED")
    monkeypatch.setattr(fleet_selectors, "current_owner", lambda *a, **k: None)
    refused("ISSUANCE_NO_OWNER", issuance.issue_registration, application_id=app_id)


def test_issue_needs_a_zone(issued, monkeypatch):
    vehicle = issued.vehicle
    type(vehicle).objects.filter(pk=vehicle.pk).update(op_zone=None)
    monkeypatch.setattr(issuance, "source_ward", lambda *a: None)
    app = SimpleNamespace(
        applicant_person_id=None, vehicle_id=vehicle.pk, vehicle=vehicle, op_zone_id=None
    )
    refused("ISSUANCE_NO_ZONE", issuance._lock_and_check, app)


def test_documents_are_remade_only_where_there_is_a_blue_book(issued, monkeypatch):
    monkeypatch.setattr(documents, "refresh_blue_book", lambda *a, **k: None)
    refused("ISSUANCE_NO_BLUE_BOOK", issuance.regenerate_documents, registration=issued)


def test_a_plate_needs_a_live_qr_code(issued, monkeypatch):
    monkeypatch.setattr(plate_print, "check_gate", lambda *a: {})
    monkeypatch.setattr(documents, "live_token", lambda reg: None)
    refused("PLATE_NO_QR", plate_print.print_plate, actor=None, registration=issued)


def test_a_card_reprint_needs_a_reason_and_an_active_registration(issued):
    refused(
        "CARD_REPRINT_REASON",
        card_print.reprint_defective,
        actor=None,
        registration=issued,
        reason=" ",
    )
    type(issued).objects.filter(pk=issued.pk).update(status="SUSPENDED")
    refused(
        "CARD_NOT_ACTIVE",
        card_print.reprint_defective,
        actor=None,
        registration=issued,
        reason="smudged",
    )


def test_a_card_needs_a_signatory_and_an_owner(issued, photo, world, monkeypatch):
    refused("CARD_NO_SIGNATORY", card_print.print_card, actor=world.actor, registration=issued)
    monkeypatch.setattr(fleet_selectors, "current_owner", lambda *a, **k: None)
    refused("CARD_NO_OWNER", card_print._owner_rows, issued, False, "A4")


def test_a_fitness_renewal_needs_an_approval_policy(issued, world, monkeypatch):
    monkeypatch.setattr(renewals, "status", lambda *a: {"blocked_by": None})
    monkeypatch.setattr(renewals.blocks, "require_clear", lambda **k: None)
    monkeypatch.setattr(engine, "start_workflow", lambda **k: False)
    refused(
        "FITNESS_RENEWAL_NO_POLICY",
        renewals.create_fitness_renewal,
        actor=world.actor,
        registration=issued,
    )
