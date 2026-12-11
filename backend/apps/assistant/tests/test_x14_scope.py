# ruff: noqa: F811
"""X14 follow-up: the cases on the officer assistant's person card follow the officer's area."""

import pytest

from apps.assistant import lookups
from apps.enforcement.enums import SubjectType
from apps.enforcement.tests.test_enforcement import officer
from apps.enforcement.tests.test_x41 import (  # noqa: F401  (fixtures and helpers)
    case_officer,
    clerk,
    division,
    file,
    seeds,
)
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_w81 import fees, issued  # noqa: F401

pytestmark = pytest.mark.django_db


def test_the_person_card_counts_only_the_cases_of_the_officers_division(
    issued, case_officer, division, django_user_model
):
    from apps.police.models import PoliceDivision

    file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    other = PoliceDivision.objects.exclude(pk=division.pk).first()
    outside = officer(django_user_model, "case_officer", other)
    owner = issued["owner"]
    assert lookups._person_cases(case_officer, "en", owner)[0].startswith("Cases: 1,")
    # an officer of another division sees no case and no number: the card calls the same
    # function as the person's history page
    assert lookups._person_cases(outside, "en", owner)[0].startswith("Cases: 0,")
