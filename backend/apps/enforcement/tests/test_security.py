# ruff: noqa: F811
"""Security fixes from docs/reports/check-W8.1-W11.1.md: through the API, as the officers."""

import pytest
from rest_framework.test import APIClient

from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.files import can_access
from apps.core.models import File
from apps.enforcement import services
from apps.enforcement.enums import SubjectType
from apps.enforcement.models import EnfCase
from apps.workflow.tests.test_engine import masters  # noqa: F401

from .test_enforcement import (  # noqa: F401
    case_officer,
    case_officer_other,
    division,
    officer,
    other_division,
    seeds,
    vehicle,
)

pytestmark = pytest.mark.django_db
BASE = "/api/v1/enforcement"


def client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def new_case(actor, division, vehicle, **kw):
    return services.file_case(
        actor=actor,
        offence_code="R19-OVERSPEED",
        subject_type=SubjectType.VEHICLE,
        subject_id=vehicle.pk,
        police_division_id=division.pk,
        **kw,
    )


def evidence_file(user, name="e.jpg", purpose=FilePurpose.EVIDENCE):
    return File.objects.create(
        bucket="b",
        object_key=f"sec/{user.pk}/{name}",
        original_name=name,
        mime_type="image/jpeg",
        size_bytes=1,
        sha256="1" * 64,
        purpose=purpose,
        uploaded_by=user,
    )


def test_there_is_no_endpoint_that_marks_an_invoice_paid(
    django_user_model, case_officer, division, vehicle
):
    case = new_case(case_officer, division, vehicle)
    operator = officer(django_user_model, "police_operator")
    resp = client(operator).post(
        f"{BASE}/fines/pay/",
        {"invoice_id": str(case.fine_invoice_id), "amount": "1"},
        format="json",
    )
    assert resp.status_code == 404
    case.fine_invoice.refresh_from_db()
    assert case.fine_invoice.paid_total == 0


def test_another_division_cannot_read_or_change_a_case(
    case_officer, case_officer_other, division, vehicle
):
    case = new_case(case_officer, division, vehicle)
    services.attach_evidence(
        case=case, actor=case_officer, file_ids=[evidence_file(case_officer).pk]
    )
    other = client(case_officer_other)
    assert other.get(f"{BASE}/cases/").json()["count"] == 0
    assert other.get(f"{BASE}/cases/{case.pk}/").status_code == 404
    for action in ("settle", "forward-to-court", "withdraw"):
        assert other.post(f"{BASE}/cases/{case.pk}/{action}/", {}).status_code == 404
    assert other.get(f"{BASE}/evidence/?case={case.pk}").json()["count"] == 0
    mine = client(case_officer)
    assert mine.get(f"{BASE}/cases/").json()["count"] == 1
    assert mine.get(f"{BASE}/evidence/?case={case.pk}").json()["count"] == 1
    assert mine.get(f"{BASE}/evidence/?case=nonsense").json()["count"] == 0


def test_a_case_cannot_be_filed_into_another_division(case_officer_other, division, vehicle):
    with pytest.raises(BusinessRuleError) as e:
        new_case(case_officer_other, division, vehicle)
    assert e.value.code == "OUTSIDE_YOUR_AREA" and e.value.status_code == 403
    assert not EnfCase.objects.exists()


def accident_body(division, vehicle):
    return {
        "vehicle_id": str(vehicle.pk),
        "police_division_id": str(division.pk),
        "accident_date": "2026-11-01",
        "location_bn": "ওয়ারী",
        "location_en": "Wari",
    }


def test_accidents_are_scoped_on_read_and_write(
    django_user_model, division, other_division, vehicle
):
    mine = officer(django_user_model, "police_admin", division)
    other = officer(django_user_model, "police_admin", other_division)
    made = client(mine).post(f"{BASE}/accidents/", accident_body(division, vehicle), format="json")
    assert made.status_code == 201, made.content
    assert client(other).get(f"{BASE}/accidents/").json()["count"] == 0
    assert client(other).get(f"{BASE}/accidents/{made.json()['id']}/").status_code == 404
    refused = client(other).post(
        f"{BASE}/accidents/", accident_body(division, vehicle), format="json"
    )
    assert refused.status_code == 403


def test_evidence_must_be_the_officers_own_evidence_upload(
    case_officer, case_officer_other, division, vehicle
):
    case = new_case(case_officer, division, vehicle)
    for bad in (
        evidence_file(case_officer_other, "theirs.jpg"),
        evidence_file(case_officer, "nid.jpg", FilePurpose.PERSON_DOC),
    ):
        with pytest.raises(BusinessRuleError) as e:
            services.attach_evidence(case=case, actor=case_officer, file_ids=[bad.pk])
        assert e.value.code == "EVIDENCE_FILE_NOT_FOUND"
    good = evidence_file(case_officer)
    services.attach_evidence(case=case, actor=case_officer, file_ids=[good.pk])
    with pytest.raises(BusinessRuleError) as e:
        services.attach_evidence(case=case, actor=case_officer, file_ids=[good.pk])
    assert e.value.code == "EVIDENCE_ALREADY_ATTACHED"
    assert case.evidence.count() == 1


def test_evidence_can_be_opened_by_officers_of_the_same_division_only(
    django_user_model, case_officer, case_officer_other, division, vehicle
):
    case = new_case(case_officer, division, vehicle)
    f = evidence_file(case_officer)
    services.attach_evidence(case=case, actor=case_officer, file_ids=[f.pk])
    colleague = officer(django_user_model, "case_officer", division)
    assert can_access(colleague, f)
    assert not can_access(case_officer_other, f)


def test_a_retry_key_belongs_to_one_user_and_one_body(
    django_user_model, case_officer, division, vehicle
):
    body = {
        "offence_code": "R19-OVERSPEED",
        "subject_type": "VEHICLE",
        "subject_id": str(vehicle.pk),
        "police_division_id": str(division.pk),
    }
    mine = client(case_officer)
    first = mine.post(f"{BASE}/cases/", body, format="json", HTTP_IDEMPOTENCY_KEY="k-1")
    again = mine.post(f"{BASE}/cases/", body, format="json", HTTP_IDEMPOTENCY_KEY="k-1")
    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json()["id"] == again.json()["id"] and EnfCase.objects.count() == 1
    changed = mine.post(
        f"{BASE}/cases/",
        {**body, "resolution_note": "x"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="k-1",
    )
    assert changed.status_code == 409
    colleague = officer(django_user_model, "case_officer", division)
    theirs = client(colleague).post(
        f"{BASE}/cases/", body, format="json", HTTP_IDEMPOTENCY_KEY="k-1"
    )
    # a case officer cannot file (no violation.record) or gets a case of their own: never mine
    assert theirs.status_code != 200
    assert theirs.json().get("id") != first.json()["id"]
