import io
from typing import Any

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from apps.core import storage


class FakeS3:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.objects[Key] = Body

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        return {"Body": io.BytesIO(self.objects[Key])}

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self.objects.pop(Key, None)


@pytest.fixture(autouse=True)
def _masters(db):
    call_command("seed_fees", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)
    cache.clear()


@pytest.fixture
def s3(monkeypatch):
    fake = FakeS3()
    monkeypatch.setattr(storage, "internal_client", lambda: fake)
    return fake


@pytest.fixture
def admin(django_user_model, grant):
    user = django_user_model.objects.create_user(
        "hp-admin@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "homepage.manage", "homepage.publish", "file.upload")
    return user


@pytest.fixture
def editor(django_user_model, grant):
    """May edit but not publish."""
    user = django_user_model.objects.create_user(
        "hp-editor@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "homepage.manage", "file.upload")
    return user


def client_of(user=None) -> APIClient:
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


def image_bytes(fmt: str = "PNG", size=(40, 30), exif: bool = False) -> bytes:
    out = io.BytesIO()
    image = Image.new("RGB", size, (20, 120, 80))
    if exif and fmt == "JPEG":
        exif_data = Image.Exif()
        exif_data[0x010E] = "secret camera description"
        image.save(out, format=fmt, exif=exif_data)
    else:
        image.save(out, format=fmt)
    return out.getvalue()


PDF = b"%PDF-1.7\n" + b"x" * 400 + b"\n%%EOF"


def public(lang: str) -> dict:
    """The published payload of a language (the test has published something)."""
    from apps.homepage import selectors

    payload = selectors.public_payload(lang)
    assert payload is not None
    return payload
