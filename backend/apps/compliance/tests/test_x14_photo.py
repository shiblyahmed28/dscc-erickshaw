# ruff: noqa: F811
"""X1.4: an inspection photo sent through the API (the serializer hands the service a UUID, not a
string, which used to reach the foreign key unconverted and unchecked)."""

import uuid

import pytest

from apps.compliance import services
from apps.core.enums import FilePurpose
from apps.core.models import File
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

from .test_fitness import URL, api, case, object_store, seeded  # noqa: F401

pytestmark = pytest.mark.django_db


def photo_of(user, name="p.jpg", mime="image/jpeg"):
    return File.objects.create(
        bucket="b",
        object_key=f"x14/{user.pk}/{name}",
        original_name=name,
        mime_type=mime,
        size_bytes=1,
        sha256="2" * 64,
        purpose=FilePurpose.VEHICLE_PHOTO,
        uploaded_by=user,
    )


@pytest.fixture
def inspection(case):
    return services.start_inspection(actor=case["police_inspector"], vehicle=case["vehicle"])


def send(case, inspection, file_id):
    item = inspection.checklist.items.filter(measure_unit="").first()
    return api(case["police_inspector"]).put(
        f"{URL}inspections/{inspection.pk}/results/",
        {"results": [{"item": item.code, "passed": True, "photo_file": str(file_id)}]},
        format="json",
    )


def test_a_photo_sent_through_the_api_is_stored_on_the_result(case, inspection):
    photo = photo_of(case["police_inspector"])
    res = send(case, inspection, photo.pk)
    assert res.status_code == 200, res.content
    assert inspection.results.get().photo_file_id == photo.pk


@pytest.mark.parametrize("kind", ["someone_elses", "unknown", "not_an_image"])
def test_a_bad_photo_is_refused_and_nothing_is_stored(case, inspection, django_user_model, kind):
    if kind == "someone_elses":
        other = django_user_model.objects.create_user("other-x14@police.local", "pw-12345-test")
        file_id = photo_of(other).pk
    elif kind == "unknown":
        file_id = uuid.uuid4()
    else:
        file_id = photo_of(case["police_inspector"], "a.pdf", "application/pdf").pk
    res = send(case, inspection, file_id)
    assert res.status_code == 422, res.content
    assert res.json()["code"] == "FILE_NOT_FOUND"
    assert not inspection.results.exists()


def test_saving_the_results_again_keeps_the_stored_photo(case, inspection):
    photo = photo_of(case["police_inspector"])
    assert send(case, inspection, photo.pk).status_code == 200
    assert send(case, inspection, photo.pk).status_code == 200
    assert inspection.results.get().photo_file_id == photo.pk
