# ruff: noqa: F811
"""P3.5: rejection with a bilingual letter, deadlines and the letter endpoints."""

import io
from datetime import date

import pytest
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.core import calendar
from apps.fleet.tests.factories import make_zone
from apps.workflow import approvals, letters, rejection
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    verify_docs,
    world,
)
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_limits import approved_up_to_final, owner_of

pytestmark = pytest.mark.django_db
REASON_BN = "প্রয়োজনীয় নথির তথ্য অসম্পূর্ণ এবং যাচাই করা যায়নি।"
REASON_EN = "The documents are incomplete and could not be verified."


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def rejected(world, person, django_capture_on_commit_callbacks):
    owner = owner_of(world, "rej")
    app, _ = approved_up_to_final(world, person, django_capture_on_commit_callbacks, owner)
    approver = person("cro")
    approvals.reject(
        actor=approver, task=open_task(app, "cro"), reason_bn=REASON_BN, reason_en=REASON_EN
    )
    app.refresh_from_db()
    return {"app": app, "cro": approver, "owner": owner}


def text_of(store, file) -> str:
    pages = PdfReader(io.BytesIO(store[file.object_key])).pages
    return " ".join(" ".join(p.extract_text().split()) for p in pages)


def test_rejection_records_the_reasons_and_the_notice_date(rejected):
    app = rejected["app"]
    assert app.state == "REJECTED" and app.decision == "REJECTED"
    day = letters.decision_day(app)
    assert app.rejection_notice_due_on == calendar.add_working_days(day, 7)
    assert letters.appeal_deadline(app) == calendar.add_working_days(day, 10)
    assert letters.appeal_deadline(app) > app.rejection_notice_due_on
    assert app.rejection_letter_file_id is None  # made by the subscriber, not in the transaction


def test_the_deadlines_always_land_on_a_working_day():
    for start in (date(2026, 11, 19), date(2026, 11, 21), date(2026, 12, 15)):
        for n in (7, 10):
            assert calendar.is_working_day(calendar.add_working_days(start, n))


def test_the_letter_names_the_application_the_reason_and_the_appeal_deadline(
    rejected, object_store, pdf_html
):
    app = rejection.generate_rejection_letter(rejected["app"].pk)
    assert app.rejection_letter_file_id and app.rejection_letter_issued_at
    text = text_of(object_store, app.rejection_letter_file)
    page = pdf_html("rejection_letter")
    assert app.application_no in text and "প্রত্যাখ্যানের নোটিশ" in page
    from apps.compliance.documents import date_bn

    # the Bangla reason, never both (ADR-X89)
    assert REASON_BN in page and REASON_EN not in page
    assert date_bn(letters.appeal_deadline(app)) in page and "১০ কার্যদিবসের" in page
    assert "Notice of Rejection" not in page and "working days" not in page
    reader = PdfReader(io.BytesIO(object_store[app.rejection_letter_file.object_key]))
    fonts = {
        f.get_object().get("/BaseFont", "") for f in reader.pages[0]["/Resources"]["/Font"].values()
    }
    assert any("Noto-Sans-Bengali" in str(f) for f in fonts)


def test_the_officer_gets_the_letter_link_and_can_regenerate(rejected, person, object_store):
    app = rejected["app"]
    approver = api(rejected["cro"])
    url = f"/api/v1/workflow/applications/{app.pk}/rejection-letter/"
    assert approver.get(url).status_code == 404  # not made yet
    out = approver.post(f"/api/v1/workflow/applications/{app.pk}/regenerate-rejection-letter/")
    assert out.status_code == 200 and out.json()["rejection_letter_issued_at"]
    assert out.json()["appeal_deadline"] == letters.appeal_deadline(app).isoformat()
    assert approver.get(url).json()["url"].startswith("https://files.test/")
    elsewhere = api(person("cro", zone=make_zone("Z1", "ক", "KA")))
    assert elsewhere.get(url).status_code == 404


@pytest.mark.automatic_issuance
def test_the_rejected_event_makes_the_letter_through_the_subscriber(
    world, person, django_capture_on_commit_callbacks, object_store
):
    owner = owner_of(world, "sub")
    app, _ = approved_up_to_final(world, person, django_capture_on_commit_callbacks, owner)
    with django_capture_on_commit_callbacks(execute=True):
        approvals.reject(
            actor=person("cro"),
            task=open_task(app, "cro"),
            reason_bn=REASON_BN,
            reason_en=REASON_EN,
        )
    app.refresh_from_db()
    assert app.rejection_letter_file_id and app.rejection_letter_issued_at
