# ruff: noqa: F811
"""X1.4: the six failure events that notified nobody now have a rule (in-app, e-mail and push,
REVISION_X §9) to the staff who can act, and each message can be built."""

import pytest
from django.core.management import call_command

from apps.core import events
from apps.notify import catalogue, event_names, services
from apps.notify.defaults import DEFAULTS
from apps.notify.models import Message
from apps.workflow.tests.test_engine import masters, person, submitted, world  # noqa: F401

pytestmark = pytest.mark.django_db

FAILURES = {
    "appeal.letter_failed": "PERMISSION:appeal.decide",
    "application.form_number_failed": "PERMISSION:registration.issue_documents",
    "application.stage_resume_failed": "PERMISSION:registration.issue_documents",
    "application.fitness_failed": "ZONE_ROLE:verification_officer",
    "issuance.documents_failed": "PERMISSION:registration.issue_documents",
    "rejection.letter_failed": "PERMISSION:registration.reject",
}


@pytest.mark.parametrize("code", sorted(FAILURES))
def test_each_failure_event_has_a_rule_a_context_and_all_three_channels(code):
    assert code not in event_names.INTERNAL
    assert code in catalogue.codes()
    rules, texts = DEFAULTS[code]
    assert rules == [(FAILURES[code], ["EMAIL", "IN_APP", "PUSH"])]
    assert set(texts) == {"EMAIL", "IN_APP", "PUSH"}


@pytest.mark.parametrize("code", ["application.stage_resume_failed", "application.fitness_failed"])
def test_the_staff_who_can_act_are_told(code, world, person):
    call_command("seed_templates", verbosity=0)
    app = submitted(world)
    staff = person("officer" if code != "application.fitness_failed" else "verification_officer")
    log = events.emit(code, payload={"application_id": app.pk, "code": "BOOM"})
    services.handle_event(log.pk)
    mine = {m.channel for m in Message.objects.filter(event=log, recipient_user=staff)}
    assert mine == {"EMAIL", "IN_APP", "PUSH"}
