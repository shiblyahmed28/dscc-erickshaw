# ruff: noqa: F811
"""G-018: refusals of the chassis, portal, maker, booking and notice screens (no other test)."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from apps.core.tests.refusals import refused
from apps.fleet import portal_views, protection
from apps.fleet import services as fleet_services
from apps.fleet.models import ChassisMaster
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)
from apps.manufacturing import company_apps
from apps.notify import views as notify_views
from apps.notify.enums import Channel
from apps.police import selectors as police_selectors
from apps.police import services as police_services
from apps.police.enums import BookingMode

pytestmark = pytest.mark.django_db


def test_only_a_frozen_chassis_is_unfrozen(make_actor):
    maker = fleet_services.create_manufacturer(
        actor=make_actor("super_admin"),
        name_bn="নমুনা",
        name_en="G018 Motors",
        licence_no="L-G018",
        licence_valid_to=timezone.localdate() + timedelta(days=365),
    )
    chassis = ChassisMaster.objects.create(
        chassis_no="G018CHASSIS01", seat_capacity=4, manufacturer=maker
    )
    refused(
        "CHASSIS_NOT_FROZEN", protection.unfreeze, actor=None, chassis=chassis, reason="mistake"
    )


def test_a_maker_submits_something():
    view = portal_views.PortalChassisViewSet()
    refused("SUBMIT_NOTHING", view.submit, SimpleNamespace(data={}))


def test_a_maker_without_a_company_licence_cannot_apply(monkeypatch):
    monkeypatch.setattr(company_apps, "company_licence", lambda maker: None)
    refused(
        "MFR_NO_COMPANY_LICENCE",
        company_apps.start,
        actor=None,
        maker=SimpleNamespace(organisation_id=None),
        kind=company_apps.RENEWAL,
    )


def test_an_in_app_notice_is_not_resent(monkeypatch):
    view = notify_views.MessageViewSet()
    monkeypatch.setattr(view, "get_object", lambda: SimpleNamespace(channel=Channel.IN_APP))
    refused("NOTIFY_NOT_RESENDABLE", view.resend, None, "x")


def test_a_proposed_inspection_date_is_in_the_future(monkeypatch):
    monkeypatch.setattr(police_selectors, "booking_mode", lambda: BookingMode.PROPOSE_ONLY)
    monkeypatch.setattr(police_services.demo, "any_inspection_date", lambda: False)
    refused(
        "BOOKING_DATES_INVALID",
        police_services.request_booking,
        actor=None,
        application=None,
        dates=[timezone.localdate() - timedelta(days=1)],
    )
