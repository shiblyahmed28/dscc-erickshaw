"""X9.1 H.4 (5): a citizen may appeal a rejected **licence** application from the portal.

The X3 audit's medium: *"Citizens cannot appeal a rejected licence application online (the notice
tells them to appeal; only a counter filing works)."*

The chain below the citizen's entry point was already licence-aware — ``appeals.file_appeal``,
``letters.appeal_deadline`` and the ``REJECTED`` state are shared with the registrations — but the
citizen's own lookup excluded the licence types, so the appeal answered 404, and the licence
application's page had no appeal form at all.

ADR-X74.
"""

import pytest
from django.core.management import call_command

from apps.core import settings_services as setting
from apps.finance import invoices
from apps.person.tests.factories import fake_nid
from apps.workflow import approvals, licence_apps
from apps.workflow.enums import LICENCE_TYPES, ApplicationType, TaskStatus
from apps.workflow.models import ApprovalTask

from .conftest import api

pytestmark = pytest.mark.django_db
C = "/api/v1/citizen/"
T = ApplicationType


@pytest.fixture
def citizen_with_person(make_citizen):
    """A citizen whose profile is filled in, so they have a person (the applicant's person)."""
    user = make_citizen()
    r = api(user).put(
        C + "me/profile/",
        {
            "nid": fake_nid(),
            "mobile": "01712344521",
            "name_en": "RAHIM UDDIN",
            "name_bn": "রহিম উদ্দিন",
            "date_of_birth": "1988-03-12",
            "gender": "MALE",
        },
        format="json",
    )
    assert r.status_code == 201, r.content
    user.refresh_from_db()
    assert user.person_id
    return user


@pytest.fixture
def licence_officer(admin_user):
    for cmd in ("seed_fees", "seed_policies"):
        call_command(cmd, verbosity=0)
    for t in LICENCE_TYPES:  # the documents are not what this test is about
        setting.change_setting(actor=admin_user, key=f"LICENCE_DOCS_{t}", value=[])
    return admin_user


def _rejected_licence_app(officer, applicant):
    """A licence application of this applicant, paid, submitted and then rejected.

    The **renewal** is the type used here: it carries no module form (the garage, the
    manufacturer and the driving types each own one — X5.1, X6.1, X7.1), so this test is about
    the appeal and not about a module's form."""
    from apps.licensing import services as licensing

    licence = licensing.issue(actor=officer, kind="GARAGE", holder_person=applicant)
    app = licence_apps.create(
        actor=officer, type=T.LICENCE_RENEWAL, applicant=applicant, renews=licence.pk
    )
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None
    invoices.mock_pay(actor=officer, invoice_id=invoice.pk)
    app.refresh_from_db()
    licence_apps.submit(actor=officer, application=app)
    task = ApprovalTask.objects.get(application=app, status=TaskStatus.PENDING)
    approvals.reject(
        actor=officer,
        task=task,
        reason_bn="জমা দেওয়া নথিগুলো সঠিক নয়",
        reason_en="The submitted documents were not correct",
    )
    app.refresh_from_db()
    return app


def test_a_citizen_can_appeal_a_rejected_licence_application(citizen_with_person, licence_officer):
    """The whole point of H.4 (5): the citizen's own appeal on a licence application works."""
    from apps.person.models import Person
    from apps.workflow.models import Appeal

    person = Person.objects.get(pk=citizen_with_person.person_id)
    app = _rejected_licence_app(licence_officer, person)
    assert app.state == "REJECTED"

    c = api(citizen_with_person)
    # the appeal page: it must not be a 404 any more
    r = c.get(f"{C}applications/{app.pk}/appeal/")
    assert r.status_code == 200, r.content
    body = r.json()
    assert body["can_appeal"] is True
    assert body["deadline"] is not None

    # and the appeal is filed
    r = c.post(
        f"{C}applications/{app.pk}/appeal/",
        {"grounds": "আমার নথি সঠিক ছিল, আবার দেখুন", "file_ids": []},
        format="json",
    )
    assert r.status_code == 201, r.content
    appeal = Appeal.objects.get(application=app)
    assert appeal.appeal_no.startswith("APL-")
    app.refresh_from_db()
    assert app.state == "APPEALED"


def test_the_citizens_own_list_still_keeps_the_licence_applications_apart(
    citizen_with_person, licence_officer
):
    """Only the *appeal* reaches the licence applications: the citizen's list keeps them in their
    own section, because they have their own pages (X3.2)."""
    from apps.person.models import Person

    person = Person.objects.get(pk=citizen_with_person.person_id)
    app = _rejected_licence_app(licence_officer, person)

    body = api(citizen_with_person).get(C + "applications/").json()
    rows = body.get("results", body) if isinstance(body, dict) else body
    assert str(app.pk) not in [str(a["id"]) for a in rows]

    # but the licence application has its own list, and it is there
    lic = api(citizen_with_person).get(C + "licence-applications/").json()
    lic_rows = lic.get("results", lic) if isinstance(lic, dict) else lic
    assert str(app.pk) in [str(a["id"]) for a in lic_rows]


def test_someone_elses_licence_application_is_not_found(citizen_with_person, licence_officer):
    """The rule of the citizen's endpoints: another person's application is simply not found."""
    from apps.person.tests.factories import make_person

    other = make_person(licence_officer, name_en="OTHER", mobile="01899999999")
    app = _rejected_licence_app(licence_officer, other)

    c = api(citizen_with_person)
    assert c.get(f"{C}applications/{app.pk}/appeal/").status_code == 404
    assert c.get(f"{C}applications/{app.pk}/letters/rejection/").status_code == 404


def test_the_rejection_letter_of_a_licence_application_is_reachable(
    citizen_with_person, licence_officer
):
    """The appeal page shows the rejection letter, so the letter must be reachable for the same
    applications."""
    from apps.person.models import Person

    person = Person.objects.get(pk=citizen_with_person.person_id)
    app = _rejected_licence_app(licence_officer, person)

    # no letter was made for this application, so the endpoint answers 404 — but not a 404 from a
    # missing route or a missing application: the application itself is found.
    c = api(citizen_with_person)
    assert c.get(f"{C}applications/{app.pk}/letters/rejection/").status_code == 404

    # with a letter on it, the citizen gets the link
    from apps.workflow import rejection

    rejection.generate_rejection_letter(app.pk, actor=licence_officer)
    app.refresh_from_db()
    assert app.rejection_letter_file_id is not None
    r = c.get(f"{C}applications/{app.pk}/letters/rejection/")
    assert r.status_code == 200, r.content
    assert r.json()["url"]
