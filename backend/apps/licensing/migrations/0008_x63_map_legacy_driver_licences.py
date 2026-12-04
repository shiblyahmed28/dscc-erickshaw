"""X6.3: the old W9.2 driver cards become DRIVING licences.

The driver card is retired for new work (ADR-X54), but the cards that are already issued stay
readable. Every old ``person_driver_licence`` row is mapped to a ``licensing.Licence`` of the kind
``DRIVING``, so the driver's licences are in one place; the old row is kept (history is never
deleted) and the link is written in ``legacy_reference`` as ``DRIVER_CARD:<uuid>``.

The number and the validity come from the settings, like every other licence. Running it twice
does nothing the second time (the ``legacy_reference`` is the marker).
"""

from django.db import migrations, models

LEGACY_PREFIX = "DRIVER_CARD:"


def _numbers(apps):
    """The DRIVING number pattern and validity, from the settings the licence engine uses."""
    from apps.core import settings_store
    from apps.licensing.enums import LicenceKind

    kind = str(LicenceKind.DRIVING)
    pattern = str(settings_store.get_value(f"LICENCE_NUMBER_PATTERN_{kind}") or "{CITY}-DL-{YYYY}-{SEQ:6}")
    raw = str(settings_store.get_value(f"LICENCE_VALIDITY_{kind}") or "60M")
    unit = raw.strip().upper()[-1:]
    months = int(raw.strip().upper()[:-1] or 0)
    return pattern, months, unit


def forward(apps, schema_editor):
    Licence = apps.get_model("licensing", "Licence")
    DriverLicence = apps.get_model("person", "DriverLicence")
    DriverProfile = apps.get_model("person", "DriverProfile")

    pattern, months, unit = _numbers(apps)
    year = 2026

    for old in DriverLicence.objects.all().order_by("issue_date"):
        reference = f"{LEGACY_PREFIX}{old.pk}"
        if Licence.objects.filter(legacy_reference=reference).exists():
            continue  # already mapped (the migration runs once, but a repeat is a no-op)
        profile = DriverProfile.objects.filter(pk=old.driver_profile_id).first()
        if profile is None:
            continue  # a card without a driver profile cannot become a licence
        person = getattr(profile, "person_id", None)
        if person is None:
            continue
        issued = old.issue_date
        if unit == "M":
            until = _add_months(issued, months) - _one_day()
        else:
            until = issued + _days(months)
        number = _number(pattern, issued.year, old.pk)
        if Licence.objects.filter(licence_no=number).exists():
            number = f"{number}-L{str(old.pk).replace('-', '')[:8]}"
        Licence.objects.create(
            kind="DRIVING",
            licence_no=number,
            holder_person_id=person,
            status="ACTIVE" if old.status == "ACTIVE" else old.status,
            status_reason=old.status_reason or "",
            issued_at=old.created_at,
            valid_from=issued,
            valid_until=until,
            pdf_file_id=old.file_id,
            legacy_reference=reference,
        )


def backward(apps, schema_editor):
    """The mapped licences are removed; the old cards are left as they were."""
    Licence = apps.get_model("licensing", "Licence")
    Licence.objects.filter(legacy_reference__startswith=LEGACY_PREFIX).delete()


# ------------------------------------------------------------------ the small helpers


def _add_months(day, months):
    """The same day N months later (the licence engine's rule)."""
    from apps.compliance.services import add_months

    return add_months(day, months)


def _one_day():
    from datetime import timedelta

    return timedelta(days=1)


def _days(count):
    from datetime import timedelta

    return timedelta(days=count)


def _number(pattern: str, year: int, seed) -> str:
    """A licence number from the pattern, with the old card's id as the sequence."""
    import re

    city = _city_code()
    text = pattern.replace("{CITY}", city).replace("{YYYY}", str(year))
    match = re.search(r"\{SEQ(?::(\d+))?\}", text)
    if match is None:
        return text
    width = int(match.group(1) or 6)
    sequence = int(str(seed).replace("-", "")[:12], 16) % (10**width)
    return text[: match.start()] + str(sequence).zfill(width) + text[match.end() :]


def _city_code() -> str:
    from apps.core import settings_store

    return str(settings_store.get_value("CITY_CODE") or "DSCC")


class Migration(migrations.Migration):
    dependencies = [
        ("licensing", "0007_x54_chassis_protection"),
        ("person", "0008_w92_driver_licence"),
    ]

    operations = [
        migrations.AddField(
            model_name="licence",
            name="legacy_reference",
            field=models.CharField(blank=True, default="", max_length=80),
        ),
        migrations.RunPython(forward, backward),
    ]
