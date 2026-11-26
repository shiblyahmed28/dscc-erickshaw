import pytest

from apps.person.tests.factories import fake_nid
from apps.workflow.tests import factories as f

from .conftest import api
from .test_application import C, fill, start

pytestmark = pytest.mark.django_db


def citizen_with_profile(make_citizen):
    user = make_citizen()
    r = api(user).put(
        C + "me/profile/", f.person_input(nid=fake_nid(), mobile="01712344521"), format="json"
    )
    assert r.status_code == 201
    user.refresh_from_db()
    return user


def test_another_citizen_gets_404_on_every_application_endpoint(make_citizen, world):
    owner = citizen_with_profile(make_citizen)
    stranger = citizen_with_profile(make_citizen)
    app_id, _ = start(owner)
    fill(api(owner), app_id, world, owner)
    api(owner).post(f"{C}applications/{app_id}/submit/")
    base = f"{C}applications/{app_id}/"
    s = api(stranger)
    assert s.get(base).status_code == 404
    assert s.put(base + "steps/vehicle/", {}, format="json").status_code == 404
    assert s.post(base + "submit/").status_code == 404
    assert s.post(base + "mock-pay-form-fee/").status_code == 404
    assert s.post(base + "withdraw/", {"reason": "x"}, format="json").status_code == 404
    assert s.get(base + "timeline/").status_code == 404
    assert s.get(C + "applications/").json() == []  # not even listed
    assert s.get(C + "vehicles/").json() == []
    # the owner still sees it and nothing changed
    assert api(owner).get(base).json()["state"] == "UNDER_DSCC_VERIFICATION"  # no policy seeded


def test_a_malformed_id_is_a_404_too(make_citizen):
    user = citizen_with_profile(make_citizen)
    assert api(user).get(C + "applications/not-a-uuid/").status_code == 404
    assert (
        api(user).get(C + "applications/00000000-0000-0000-0000-000000000000/").status_code == 404
    )


def test_a_draft_cannot_be_edited_by_the_citizen_it_was_assisted_for(make_citizen, world):
    """A counter draft made by staff for a person is not editable through the citizen API."""
    user = citizen_with_profile(make_citizen)
    counter_draft = world.draft()
    assert (
        api(user)
        .put(f"{C}applications/{counter_draft.pk}/steps/vehicle/", {}, format="json")
        .status_code
        == 404
    )


def test_staff_tokens_are_refused_on_every_citizen_endpoint(staff_user, make_citizen):
    staff = staff_user("page.applications", "application.create_counter", "page.owners")
    c = api(staff)
    for method, url in [
        ("get", "me/"),
        ("put", "me/profile/"),
        ("patch", "me/profile/"),
        ("get", "applications/"),
        ("post", "applications/"),
        ("get", "applications/x/"),
        ("put", "applications/x/steps/vehicle/"),
        ("post", "applications/x/submit/"),
        ("post", "applications/x/withdraw/"),
        ("get", "applications/x/timeline/"),
        ("post", "applications/x/mock-pay-form-fee/"),
        ("get", "vehicles/"),
        ("get", "garages/approved/"),
        ("get", "zones/"),
        ("get", "models/"),
        ("get", "wards/"),
        ("post", "files/"),
    ]:
        r = getattr(c, method)(C + url, {}, format="json")
        assert r.status_code == 403, (method, url, r.status_code)


def test_anonymous_requests_are_refused(client):
    assert client.get(C + "me/").status_code in (401, 403)


def test_a_citizen_token_is_refused_on_officer_endpoints(make_citizen):
    c = api(citizen_with_profile(make_citizen))
    for url in (
        "/api/v1/workflow/drafts/",
        "/api/v1/workflow/applications/",
        "/api/v1/workflow/wizard/zones/",
        "/api/v1/person/persons/",
        "/api/v1/fleet/vehicles/",
        "/api/v1/search/?q=abc",
    ):
        assert c.get(url).status_code == 403, url


def test_uploads_are_limited_to_citizen_purposes_owned_by_the_uploader_and_throttled(
    make_citizen, monkeypatch
):
    from django.core.cache import cache
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.core import storage
    from apps.core.models import File

    monkeypatch.setattr(storage, "put_object", lambda key, data, content_type: None)
    cache.clear()
    user = citizen_with_profile(make_citizen)
    pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"

    def upload(purpose):
        return api(user).post(
            C + "files/",
            {"file": SimpleUploadedFile("a.pdf", pdf, "application/pdf"), "purpose": purpose},
            format="multipart",
        )

    ok = upload("APPLICATION_DOC")
    assert ok.status_code == 201, ok.content
    stored = File.objects.get(pk=ok.json()["id"])
    assert stored.uploaded_by_id == user.pk and stored.purpose == "APPLICATION_DOC"
    assert stored.object_key.startswith("citizen/")
    assert upload("IMPORT").status_code == 400  # not a citizen purpose
    codes = [upload("VEHICLE_PHOTO").status_code for _ in range(30)]
    assert codes[:28] == [201] * 28 and 429 in codes  # 30 an hour in all
    cache.clear()
