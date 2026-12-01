# ruff: noqa: F811
"""X1.5 audit fixes in W8.1: a portal transfer never shows whether the buyer's NID is on record,
transfer files must be the asker's own application uploads, and a service whose fee DSCC has
not set is flagged."""

import pytest

from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.finance.models import FeeType
from apps.fleet.tests.factories import make_person
from apps.person.tests.factories import fake_nid
from apps.workflow import requests, service_requests
from apps.workflow.enums import ApplicationType, Flag
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_limits import owner_of
from apps.workflow.tests.test_w81 import fees, issued, upload_for  # noqa: F401

pytestmark = pytest.mark.django_db


def portal_refusal(issued, data):
    from apps.citizen import services as citizen_services

    with pytest.raises(BusinessRuleError) as e:
        citizen_services.registration_request(
            user=issued["world"].actor, registration=issued["reg"], type="TRANSFER", data=data
        )
    return e.value.code


@pytest.mark.parametrize("missing", ["consent", "nid_copy_bad"])
def test_a_portal_transfer_answers_the_same_for_a_known_and_an_unknown_nid(issued, missing):
    known_nid = fake_nid()
    make_person(issued["world"].actor, nid=known_nid, name_bn="ক্রেতা", name_en="BUYER X15")
    answers = []
    for nid in (known_nid, fake_nid()):
        data = {"new_owner_nid": nid}
        if missing == "nid_copy_bad":
            data["consent_file_id"] = str(upload_for(issued["world"].actor).pk)
            data["nid_copy_file_id"] = "00000000-0000-0000-0000-000000000000"
        answers.append(portal_refusal(issued, data))
    assert answers[0] == answers[1], answers
    assert not Application.objects.filter(type=ApplicationType.TRANSFER).exists()


def test_transfer_files_must_be_application_uploads(issued):
    actor = issued["world"].actor
    photo = upload_for(actor)
    File.objects.filter(pk=photo.pk).update(purpose=FilePurpose.EVIDENCE)
    buyer = owner_of(issued["world"], "x15b")
    with pytest.raises(BusinessRuleError) as e:
        requests.create_request(
            actor=actor,
            type="TRANSFER",
            registration=issued["reg"],
            data={"new_owner_id": str(buyer.pk), "consent_file_id": str(photo.pk)},
        )
    assert e.value.code == "TRANSFER_CONSENT_REQUIRED"


def test_a_service_with_a_fee_dscc_has_not_set_is_flagged(issued):
    FeeType.objects.filter(code="VEHICLE_CHANGE").update(is_active=False)
    from apps.finance import fees as fee_lookup

    fee_lookup.bump_version()
    app = service_requests.create_service_request(
        actor=issued["world"].actor,
        type=ApplicationType.VEHICLE_CHANGE,
        registration=issued["reg"],
        data={"battery_type": "LIFEPO4", "capacity_ah": "50", "serial_no": "BATT-X15"},
    )
    assert Flag.FEE_PENDING_DSCC in app.flags
