# ruff: noqa: F811
"""X1.1: only NEW and REGULARISE applications count toward the per-NID limit (an allowlist), and
two parallel submissions at limit - 1 under BLOCK let only one through."""

import threading

import pytest
from django.db import connection
from django.utils import timezone

from apps.core import rules
from apps.core.exceptions import BusinessRuleError
from apps.workflow import limits, services
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_limits import app_row, owner_of, register, set_mode

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "type_",
    [
        "TRANSFER",
        "DUPLICATE_PLATE",
        "DUPLICATE_BLUE_BOOK",
        "CANCEL",
        "FITNESS_RENEWAL",
        "OWNER_CHANGE",
        "VEHICLE_CHANGE",
        "DRIVER_CHANGE",
        "DRIVER_CARD",
    ],
)
def test_requests_on_a_registration_never_count(world, type_):
    owner = owner_of(world, f"req-{type_}")
    a = app_row(owner, world.zone, "UNDER_DSCC_VERIFICATION")
    Application.objects.filter(pk=a.pk).update(type=type_)
    assert limits.check_nid(owner).breakdown["open"] == 0


@pytest.mark.parametrize("type_", ["NEW", "REGULARISE"])
def test_new_and_regularise_count(world, type_):
    owner = owner_of(world, f"reg-{type_}")
    a = app_row(owner, world.zone, "UNDER_DSCC_VERIFICATION")
    Application.objects.filter(pk=a.pk).update(type=type_)
    assert limits.check_nid(owner).breakdown["open"] == 1


def test_a_type_added_later_does_not_count_by_default():
    from apps.workflow.enums import LIMIT_COUNTED_TYPES, ApplicationType

    assert set(LIMIT_COUNTED_TYPES) == {ApplicationType.NEW, ApplicationType.REGULARISE}


@pytest.mark.django_db(transaction=True)
def test_two_parallel_new_submits_at_limit_minus_one_only_one_passes(world):
    owner = owner_of(world, "par-submit")
    set_mode("BLOCK")
    for _ in range(rules.nid_limit(timezone.localdate()).limit - 1):
        register(owner, world.zone)
    drafts = [
        world.fill(world.draft(), owner={"mode": "existing", "person_id": str(owner.pk)})
        for _ in range(2)
    ]
    outcome: list[str] = []
    gate = threading.Barrier(2)

    def go(app):
        try:
            gate.wait()
            services.submit_application(actor=world.actor, application=app)
            outcome.append("ok")
        except BusinessRuleError as exc:
            outcome.append(exc.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=go, args=(d,)) for d in drafts]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcome) == ["NID_LIMIT_EXCEEDED", "ok"]
