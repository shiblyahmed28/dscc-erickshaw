"""G-018: every refusal of the geography services has a test that fails if the check is removed."""

import uuid

import pytest

from apps.core.tests.refusals import refused
from apps.geo import address, area_services, services
from apps.geo.models import OpZone

pytestmark = pytest.mark.django_db


def test_a_ward_that_does_not_exist_is_refused():
    refused("ADDRESS_WARD_UNKNOWN", address.resolve_address, ward_id=uuid.uuid4())


def test_a_zone_number_is_between_1_and_99(seeded, actor):
    zone = OpZone.objects.first()
    for number in (0, 100, "3"):
        refused(
            "ZONE_NUMBER_INVALID",
            services.update_op_zone,
            actor=actor,
            zone=zone,
            changes={"zone_number": number},
        )


def test_an_unknown_import_batch_and_unlisted_area_are_refused(actor):
    missing = uuid.uuid4()
    refused("AREA_BATCH_NOT_FOUND", area_services.rollback_batch, actor=actor, batch_id=missing)
    refused("UNLISTED_NOT_FOUND", area_services._unlisted_pending, missing)
