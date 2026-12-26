# ruff: noqa: RUF001
"""B-136: the papers looked at in the walk of W27."""

import io

import pytest
from django.template.loader import render_to_string
from pypdf import PdfReader

from apps.core import pdf
from apps.licensing import documents

pytestmark = pytest.mark.django_db


def _place_context(settings):
    day = {"bn": "২৬ ডিসেম্বর ২০২৬ খ্রিস্টাব্দ", "en": "26 December 2026"}
    return {
        "city": {"name_bn": "ঢাকা দক্ষিণ সিটি কর্পোরেশন", "short_bn": "ডিএসসিসি"},
        "title_bn": "গ্যারেজ লাইসেন্স",
        "is_active": False,
        "status_bn": "স্থগিত",
        "licence_no": "DSCC-GRL-2026-00006",
        "holder": {"bn": "আব্দুল মিয়া"},
        "subject": {"bn": "আল-আমিন গ্যারেজ"},
        "ward": {"bn": "ওয়ার্ড ১৪"},
        "issued_on": day,
        "valid_from": day,
        "valid_until": day,
        "place": {
            "heading": "গ্যারেজের বিবরণ",
            "rows": [("নাম", "আল-আমিন গ্যারেজ")] * 5,
            "owner": [("নাম", "আব্দুল মিয়া")] * 6,
        },
        "signatory": {
            "name_bn": "কামরুল উদ্দিন",
            "designation_bn": "প্রধান রাজস্ব কর্মকর্তা",
            "office_bn": "ঢাকা দক্ষিণ সিটি কর্পোরেশন",
        },
    }


def test_a_garage_licence_keeps_its_signature_on_its_one_page(settings):
    """The three blocks filled the page and the signature stood alone on a second sheet."""
    body = pdf.render_bytes(documents.TEMPLATE, _place_context(settings))
    assert len(PdfReader(io.BytesIO(body)).pages) == 1


def test_a_licence_letter_names_no_chassis_and_no_registration_rule():
    for template in ("pdf/rejection_letter.html", "pdf/appeal_letter.html"):
        licence = render_to_string(template, {"licence": True, "application_no": "MLA-1"})
        registration = render_to_string(template, {"licence": False, "application_no": "APP-1"})
        assert "বিধি ৪" not in licence and "চেসিস" not in licence
        assert "বিধি ৪" in registration
