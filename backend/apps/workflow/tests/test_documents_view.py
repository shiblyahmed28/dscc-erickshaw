# ruff: noqa: F811  (pytest fixtures imported from other test modules are re-declared as arguments)
"""R2.3: inline file links for staff of any zone (police too), citizens only their own, and the
photo/document blocks of the profiles."""

import pytest
from rest_framework.test import APIClient

from apps.core import storage
from apps.core.enums import FilePurpose
from apps.core.models import File
from apps.fleet.tests.factories import make_zone
from apps.iam.enums import ScopeType
from apps.workflow.models import ApplicationDocument
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_registration_api import issued  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def photo(issued):
    doc = (
        ApplicationDocument.objects.filter(application=issued["app"], doc_type="PHOTO")
        .select_related("file")
        .first()
    )
    assert doc is not None and doc.file is not None
    return doc.file


def test_inline_link_asks_the_browser_to_show_the_file_and_names_the_type(
    photo, person, monkeypatch
):
    seen: list[bool] = []
    real = storage.presign_get

    def spy(key, filename, *, expires=None, inline=False):
        seen.append(inline)
        return real(key, filename, expires=expires, inline=inline)

    monkeypatch.setattr(storage, "presign_get", spy)
    c = api(person("officer"))
    body = c.get(f"/api/v1/core/files/{photo.pk}/url/", {"inline": "1"}).json()
    assert body["mime_type"] == photo.mime_type and body["name"] == photo.original_name
    c.get(f"/api/v1/core/files/{photo.pk}/url/")
    assert seen == [True, False]


def test_links_expire_in_five_minutes(photo, person, settings):
    from datetime import datetime

    out = api(person("officer")).get(f"/api/v1/core/files/{photo.pk}/url/", {"inline": "1"}).json()
    left = (datetime.fromisoformat(out["expires_at"]) - datetime.now().astimezone()).total_seconds()
    assert 0 < left <= settings.FILE_URL_EXPIRES_SECONDS == 300


def test_staff_of_another_zone_and_police_may_view_but_citizens_and_strangers_may_not(
    photo,
    person,
    django_user_model,
):
    other = make_zone("Z8", "খ", "KHA")
    assert (
        api(person("officer", zone=other)).get(f"/api/v1/core/files/{photo.pk}/url/").status_code
        == 200
    )
    assert (
        api(person("police_viewer", scope=ScopeType.ALL))
        .get(f"/api/v1/core/files/{photo.pk}/url/")
        .status_code
        == 200
    )
    citizen = django_user_model.objects.create_user("c@x.com", "pw-12345-test", user_type="CITIZEN")
    assert api(citizen).get(f"/api/v1/core/files/{photo.pk}/url/").status_code == 404
    nobody = django_user_model.objects.create_user("n@x.com", "pw-12345-test", user_type="STAFF")
    assert api(nobody).get(f"/api/v1/core/files/{photo.pk}/url/").status_code == 404
    assert APIClient().get(f"/api/v1/core/files/{photo.pk}/url/").status_code in (401, 403)


def test_a_citizen_still_reaches_a_file_they_uploaded(django_user_model):
    citizen = django_user_model.objects.create_user(
        "c2@x.com", "pw-12345-test", user_type="CITIZEN"
    )
    mine = File.objects.create(
        bucket="b",
        object_key="x/mine.png",
        original_name="mine.png",
        mime_type="image/png",
        size_bytes=1,
        sha256="0" * 64,
        purpose=FilePurpose.APPLICATION_DOC,
        uploaded_by=citizen,
    )
    assert api(citizen).get(f"/api/v1/core/files/{mine.pk}/url/").status_code == 200


def test_storage_header_is_inline_only_when_asked():
    assert storage.content_disposition("ছবি.png", inline=True).startswith("inline;")
    assert storage.content_disposition("a.png").startswith("attachment;")


def test_owner_profile_shows_the_application_photo_and_documents_to_police_in_any_zone(
    issued,
    person,
    photo,
):
    owner = issued["reg"].owner_person
    police = api(person("police_viewer", scope=ScopeType.ALL))
    out = police.get(f"/api/v1/person/owners/{owner.pk}/summary/")
    assert out.status_code == 200
    data = out.json()
    photo_files = {
        str(d.file_id)
        for d in ApplicationDocument.objects.filter(application=issued["app"], doc_type="PHOTO")
    }
    assert data["person"]["photo_file"] in photo_files and photo.pk
    assert data["person"]["photo_source"] == "APPLICATION"
    kinds = {d["kind"] for d in data["documents"]}
    assert "PHOTO" in kinds and all(d["file"] for d in data["documents"])


def test_vehicle_profile_lists_the_application_documents(issued, person):
    reg = issued["reg"]
    out = api(person("officer")).get(f"/api/v1/fleet/vehicles/{reg.vehicle_id}/profile/").json()
    assert {d["origin"] for d in out["documents"]} == {"APPLICATION"}
    assert any(d["kind"] == "PHOTO" for d in out["documents"])
