"""W2.1: a counter application gives its owner a citizen account, after the commit."""

import pytest

from apps.iam import tasks
from apps.workflow import services
from apps.workflow.enums import Channel
from apps.workflow.tests.factories import World

pytestmark = pytest.mark.django_db


@pytest.fixture
def world(actor):
    return World(actor)


def test_submitting_a_counter_application_schedules_the_owner_account(
    world, settings, monkeypatch, django_capture_on_commit_callbacks
):
    settings.COUNTER_ACCOUNTS_ENABLED = True
    calls: list[tuple] = []
    monkeypatch.setattr(tasks.create_counter_account, "delay", lambda *a: calls.append(a))
    app = world.fill(world.draft())
    with django_capture_on_commit_callbacks(execute=True):
        done = services.submit_application(actor=world.actor, application=app)
    assert done.channel == Channel.COUNTER
    assert calls == [(str(done.applicant_person_id), str(world.actor.pk))]


def test_nothing_is_scheduled_when_counter_accounts_are_off_or_the_submit_fails(
    world, settings, monkeypatch, django_capture_on_commit_callbacks
):
    calls: list[tuple] = []
    monkeypatch.setattr(tasks.create_counter_account, "delay", lambda *a: calls.append(a))
    settings.COUNTER_ACCOUNTS_ENABLED = False
    with django_capture_on_commit_callbacks(execute=True):
        services.submit_application(actor=world.actor, application=world.fill(world.draft()))
    assert calls == []
    settings.COUNTER_ACCOUNTS_ENABLED = True
    with django_capture_on_commit_callbacks(execute=True), pytest.raises(Exception):  # noqa: B017
        services.submit_application(actor=world.actor, application=world.draft())  # incomplete
    assert calls == []
