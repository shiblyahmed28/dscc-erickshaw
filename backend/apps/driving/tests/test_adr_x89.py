"""ADR-X89: a driver profile comes with the driving licence application; the papers are Bangla."""

import pytest
from django.template.loader import render_to_string

from apps.licensing import documents
from apps.person import selectors
from apps.person.models import DriverProfile

from .test_x61_driving_licence import applicant, officer, submitted  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db


def test_the_submitted_application_opens_the_driver_profile(officer, applicant):  # noqa: F811
    assert not DriverProfile.objects.filter(person=applicant).exists()
    app = submitted(officer, applicant)
    assert DriverProfile.objects.filter(person=applicant).exists()
    row = selectors.search_persons(is_driver=True).get(pk=applicant.pk)
    assert row.has_licence_application and app.submitted_at


def test_an_old_profile_without_an_application_is_listed_with_the_warning(applicant):  # noqa: F811
    DriverProfile.objects.create(person=applicant, driver_no="OLD-DRV-X89")
    row = selectors.search_persons(is_driver=True).get(pk=applicant.pk)
    assert row.has_licence_application is False


def test_the_licence_paper_prints_bangla_labels_and_english_only_values():
    html = render_to_string(
        documents.TEMPLATE,
        {
            "city": {"name_bn": "শহর", "name_en": "City"},
            "title_bn": "লাইসেন্স",
            "title_en": "Licence",
            "holder": {"bn": "ক", "en": "Holder In English"},
            "subject": {"bn": "", "en": "Model E1"},
            "issued_on": {"bn": "১", "en": "1"},
            "valid_from": {"bn": "১", "en": "1"},
            "valid_until": {"bn": "২", "en": "2"},
            "signatory": {},
            "is_active": True,
        },
    )
    body = html.split("</style>")[1]
    assert "Model E1" in body  # a value stored only in English is printed
    for english in ("Holder In English", "City", "Licence details", "Issued on", "Valid until"):
        assert english not in body
