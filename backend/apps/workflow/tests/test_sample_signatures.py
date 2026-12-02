# ruff: noqa: F811
"""`seed_sample_signatures` (development only): a generated signature for the seeded admins."""

import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from PIL import Image

from apps.iam import signatory
from apps.iam.models import StaffProfile
from apps.iam.services import profiles
from apps.workflow.tests.test_engine import (  # noqa: F401
    masters,
    person,
    world,
)
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db


def run(monkeypatch, email, *args):
    monkeypatch.setenv("SEED_ADMIN_EMAILS", email)
    call_command("seed_sample_signatures", *args, verbosity=0)


def test_admins_get_a_valid_sample_signature_and_become_the_signatory(
    person, object_store, monkeypatch, settings
):
    settings.DEBUG = True
    admin = person("dscc_admin")
    run(monkeypatch, admin.email)
    profile = StaffProfile.objects.get(user=admin)
    assert profile.signature_file_id
    png = object_store[profile.signature_file.object_key]
    with Image.open(io.BytesIO(png)) as img:
        assert img.format == "PNG" and img.size == (600, 200) and img.mode == "RGBA"
    assert profiles.SIGNATURE_WIDTH[0] <= 600 <= profiles.SIGNATURE_WIDTH[1]
    for kind in ("plate", "card", "mushak", "licence"):
        assert signatory.resolve(kind)["user_id"] == str(admin.pk)
    first = profile.signature_file_id
    run(monkeypatch, admin.email)  # idempotent: an existing signature is kept
    assert StaffProfile.objects.get(user=admin).signature_file_id == first
    run(monkeypatch, admin.email, "--replace")
    assert StaffProfile.objects.get(user=admin).signature_file_id != first


def test_it_is_refused_outside_development(person, monkeypatch, settings):
    settings.DEBUG = False
    admin = person("dscc_admin")
    monkeypatch.setenv("SEED_ADMIN_EMAILS", admin.email)
    with pytest.raises(CommandError):
        call_command("seed_sample_signatures", verbosity=0)
    assert not StaffProfile.objects.filter(user=admin, signature_file__isnull=False).exists()
