# ruff: noqa: F811
"""X1.4: REGULARISE (Rule 4(13)) runs the NEW chain with one extra required document."""

import pytest
from django.core.management import call_command

from apps.fleet.models import Registration
from apps.workflow import issuance, required_documents, simulation
from apps.workflow.enums import ApplicationType, StageKind
from apps.workflow.management.commands.seed_policies import NEW_REGISTRATION
from apps.workflow.models import Application, ApprovalPolicy, ApprovalStep
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401

pytestmark = pytest.mark.django_db


def chain(app_type):
    policy = ApprovalPolicy.objects.get(
        application_type=app_type, op_zone__isnull=True, is_active=True
    )
    return [
        (s.code, s.stage_kind, s.fee_code, s.role.code if s.role else None, tuple(s.gates))
        for s in policy.steps.order_by("step_no")
    ]


def test_regularise_has_the_same_stages_gates_and_roles_as_a_new_registration(masters):
    new = chain(ApplicationType.NEW)
    assert chain(ApplicationType.REGULARISE) == new
    assert [c for c, *_ in new] == [s["code"] for s in NEW_REGISTRATION]
    assert {"REG_FEE", "VERIFICATION", "FINAL_APPROVAL", "ISSUANCE"} <= {c for c, *_ in new}


def test_the_old_unstaged_policy_is_replaced_by_a_new_version(masters):
    policy = ApprovalPolicy.objects.get(
        application_type=ApplicationType.REGULARISE, is_active=True, op_zone__isnull=True
    )
    ApprovalStep.objects.filter(policy=policy, stage_kind=StageKind.PAYMENT).delete()
    call_command("seed_policies", verbosity=0)
    now = ApprovalPolicy.objects.get(
        application_type=ApplicationType.REGULARISE, is_active=True, op_zone__isnull=True
    )
    assert now.pk != policy.pk and now.version == policy.version + 1
    policy.refresh_from_db()
    assert policy.is_active is False  # kept as history
    assert chain(ApplicationType.REGULARISE) == chain(ApplicationType.NEW)


def test_only_regularise_needs_proof_that_the_vehicle_on_the_road_is_theirs():
    new = {d.key for d in required_documents.documents_for(ApplicationType.NEW)}
    regularise = {d.key: d for d in required_documents.documents_for(ApplicationType.REGULARISE)}
    assert set(regularise) == new | {"vehicle_proof"}
    assert regularise["vehicle_proof"].required and "vehicle_proof" not in new


def test_a_regularisation_walks_the_whole_chain_to_issuance_and_handover(
    world, person, django_capture_on_commit_callbacks, object_store
):
    call_command("seed_fees", verbosity=0)  # so the payment stages really bill (not skipped)
    app, _ = approved(
        world, person, django_capture_on_commit_callbacks, kind=ApplicationType.REGULARISE
    )
    reg = issuance.issue_registration(application_id=app.pk)
    done = simulation.run_to_end(
        Application.objects.get(pk=app.pk), payer=world.actor, officer=person("dscc_admin")
    )
    assert done.state == "COLLECTED"
    assert Registration.objects.get(pk=reg.pk).status == "ACTIVE"
    paid = set(
        done.workflow_steps.filter(stage_kind=StageKind.PAYMENT).values_list("code", "status")
    )
    assert {("FITNESS_FEE", "DONE"), ("REG_FEE", "DONE")} <= paid, sorted(paid)
