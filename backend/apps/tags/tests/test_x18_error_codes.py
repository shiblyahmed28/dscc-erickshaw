# ruff: noqa: F811
"""G-018: every refusal of the tag services has a test that fails if the check is removed."""

from types import SimpleNamespace

import pytest
from django.utils import timezone

from apps.core.tests.refusals import refused
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)
from apps.tags import services, watch
from apps.tags.enums import ReaderKind, TagKind, WatchRule, WatchStatus
from apps.tags.models import Reader, WatchEvent

pytestmark = pytest.mark.django_db


def test_a_chip_uid_is_registered_once(actor, chips):
    refused(
        "TAG_UID_TAKEN",
        services.create_batch,
        actor=actor,
        kind=TagKind.CHASSIS_CHIP,
        supplier="Second",
        key_id="",
        uids=[chips[0].uid],
        simulated=True,
    )


def test_a_watch_event_is_dismissed_with_a_note(actor):
    refused("WATCH_NOTE_REQUIRED", watch.dismiss, actor=actor, event=None, note="   ")


def test_a_closed_watch_event_cannot_be_acted_on(actor, make_actor):
    organisation = make_actor("dscc_admin").organisation
    reader = Reader.objects.create(
        code="G018-R",
        name="r",
        kind=ReaderKind.values[0],
        organisation=organisation,
        secret_enc=b"x",
    )
    event = WatchEvent.objects.create(
        rule=WatchRule.TAG_UNKNOWN,
        status=WatchStatus.DISMISSED,
        reader=reader,
        first_seen_at=timezone.now(),
        last_seen_at=timezone.now(),
    )
    refused("WATCH_NOT_OPEN", watch.dismiss, actor=actor, event=event, note="done")


def test_a_case_needs_a_vehicle(actor):
    event = SimpleNamespace(registration_id=None)
    refused("WATCH_NO_VEHICLE", watch.open_case, actor=actor, event=event)
