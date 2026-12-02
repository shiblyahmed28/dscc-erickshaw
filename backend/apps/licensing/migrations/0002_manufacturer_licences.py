"""X3.1: the manufacturers' typed licences become MANUFACTURER licence records (demo data).

The code is a frozen copy of ``apps.licensing.adoption`` as it was when this migration was written
(a migration must not change when the live module does). Reverse: every LICENCE QR token goes (the
licences go with ``0001``), then the adopted records."""

import secrets
from datetime import date
from typing import Any

from django.db import migrations
from django.utils import timezone

MARK = "migration licensing.0002"


def adopt_manufacturers(apps: Any, today: date | None = None) -> int:
    Manufacturer = apps.get_model("fleet", "Manufacturer")
    Licence = apps.get_model("licensing", "Licence")
    LicenceEvent = apps.get_model("licensing", "LicenceEvent")
    QrToken = apps.get_model("fleet", "QrToken")
    ContentType = apps.get_model("contenttypes", "ContentType")
    today = today or timezone.localdate()
    maker_type, _ = ContentType.objects.get_or_create(app_label="fleet", model="manufacturer")
    made = 0
    for maker in Manufacturer.objects.exclude(organisation=None).order_by("created_at"):
        number = (maker.licence_no or "").strip()
        end = maker.licence_valid_to
        if not number or end is None:
            continue
        if Licence.objects.filter(
            kind="MANUFACTURER", organisation_id=maker.organisation_id
        ).exists():
            continue
        if Licence.objects.filter(licence_no=number).exists():
            # two makers typed the same number: the later one gets a suffix, on the maker too, so
            # the mirror and the record agree (ADR-X31)
            number = f"{number}-{str(maker.pk)[:4].upper()}"
            Manufacturer.objects.filter(pk=maker.pk).update(licence_no=number)
        start = min(timezone.localtime(maker.created_at).date(), end, today)
        licence = Licence.objects.create(
            kind="MANUFACTURER",
            licence_no=number,
            organisation_id=maker.organisation_id,
            subject_type=maker_type,
            subject_id=maker.pk,
            status="ACTIVE" if end >= today else "EXPIRED",
            issued_at=maker.created_at,
            valid_from=start,
            valid_until=end,
        )
        LicenceEvent.objects.create(licence=licence, type="ADOPTED", data={"from": MARK})
        QrToken.objects.create(
            target_type="LICENCE", target_id=licence.pk, token=secrets.token_urlsafe(16)
        )
        made += 1
    return made


def forget_adopted(apps: Any) -> None:
    """Reverse: remove only the licences this migration recorded (and their events and QR)."""
    Licence = apps.get_model("licensing", "Licence")
    LicenceEvent = apps.get_model("licensing", "LicenceEvent")
    QrToken = apps.get_model("fleet", "QrToken")
    ids = list(
        LicenceEvent.objects.filter(type="ADOPTED", data__from=MARK).values_list(
            "licence_id", flat=True
        )
    )
    QrToken.objects.filter(target_type="LICENCE", target_id__in=ids).delete()
    LicenceEvent.objects.filter(licence_id__in=ids).delete()
    Licence.objects.filter(pk__in=ids).delete()


def forwards(apps: Any, schema_editor: Any) -> None:
    adopt_manufacturers(apps)


def backwards(apps: Any, schema_editor: Any) -> None:
    apps.get_model("fleet", "QrToken").objects.filter(target_type="LICENCE").delete()
    forget_adopted(apps)


class Migration(migrations.Migration):
    dependencies = [
        ("licensing", "0001_initial"),
        ("fleet", "0021_qr_target_licence"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
