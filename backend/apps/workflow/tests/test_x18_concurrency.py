# ruff: noqa: F811
"""X18 §4.6: the races no earlier test covers. Payments, issuance, NID limits, chassis claims,
chassis reviews and exam attempts already have their own; these are a double submit of one
application, two officers approving one task, and one counter operator closing the day twice.
Exactly one wins and nothing is counted twice."""

import threading
from decimal import Decimal

import pytest
from django.db import connection

from apps.core.exceptions import BusinessRuleError
from apps.finance import counter_day
from apps.workflow import approvals, services
from apps.workflow.models import Application, ApplicationEvent, ApprovalTask
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    legacy_chain,
    masters,
    open_task,
    person,
    submitted,
    verify_docs,
    world,
)


def _race(work, n=2):
    results: list[str] = []

    def go(i):
        try:
            work(i)
            results.append("ok")
        except BusinessRuleError as exc:
            results.append(exc.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=go, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return sorted(results)


@pytest.mark.django_db(transaction=True)
def test_one_application_submitted_twice_at_once_is_submitted_once(world):
    app = world.fill(world.draft())
    outcome = _race(
        lambda _i: services.submit_application(
            actor=world.actor, application=Application.objects.get(pk=app.pk)
        )
    )
    assert outcome == ["APPLICATION_NOT_DRAFT", "ok"]
    submitted_events = ApplicationEvent.objects.filter(application=app, event__icontains="submit")
    assert submitted_events.count() <= 1
    assert Application.objects.get(pk=app.pk).state != "FORM_BOUGHT"


@pytest.mark.django_db(transaction=True)
def test_two_officers_approving_one_task_at_once_only_one_decision_stands(
    world, person, legacy_chain
):
    officers = [person("officer"), person("officer")]
    app = submitted(world)
    verify_docs(app)
    task = open_task(app, "officer")
    outcome = _race(
        lambda i: approvals.approve(
            actor=officers[i], task=ApprovalTask.objects.get(pk=task.pk), comment="ok"
        )
    )
    assert outcome.count("ok") == 1 and len(outcome) == 2, outcome
    refused = next(o for o in outcome if o != "ok")
    assert refused in {"TASK_NOT_OPEN", "TASK_CLAIMED_BY_OTHER"}
    decided = ApprovalTask.objects.filter(pk=task.pk).exclude(status="PENDING").count()
    assert decided == 1


@pytest.mark.django_db(transaction=True)
def test_the_same_operator_closing_the_day_twice_at_once_closes_it_once(world):
    outcome = _race(
        lambda _i: counter_day.close_day(actor=world.actor, cash_counted=Decimal("0")),
    )
    assert outcome == ["COUNTER_DAY_CLOSED", "ok"]
    assert counter_day.CounterDay.objects.filter(operator=world.actor).count() == 1
