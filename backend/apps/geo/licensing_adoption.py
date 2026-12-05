"""The demo garages and charging points get their licences (X7.3, data migration ``geo.0010``).

A garage is created only by a licence (REVISION_X §2 item 6: "no manual garage creation
anywhere"), so the demo places that the seed made **by hand** need a licence too — otherwise
they cannot be picked in a registration and the demo breaks.

Only the **sample** places are adopted (``is_sample``). The places that came in through the
field-data import are real places of the city: they earn their licence through the licence
application (X7.2), not through a data migration.

Written against an app registry, so the migration passes its historical models and a test passes
the live ones. Idempotent: a place that already holds a licence of its kind is left alone.

The number and the validity come from the settings, like every other licence:

* ``LICENCE_NUMBER_PATTERN_GARAGE`` — ``{CITY}-GRL-{YYYY}-{SEQ:5}``
* ``LICENCE_VALIDITY_GARAGE`` — ``12M``

The number is taken from the **canonical series** (``core.numbering``: ``LIC-GARAGE-2026``), the
same counter every real licence of the kind uses — so the demo licences and the real ones share
one sequence and never collide (the audit finding F1).

A garage licence needs a **person** as its holder (``licensing_person_kinds_have_person``), and
the demo places have no owner. So a **demo owner** is made for them: one person per city, reused
by every demo place that needs one.
"""

import re
import secrets
from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

# the marker on the licence event: this module's licences are the ones it wrote
MARK = "migration geo.0010"
# the reference written on the licence, so the reverse finds exactly these rows
LEGACY_PREFIX = "GEO_PLACE:"
# the demo owner the demo places share
DEMO_OWNER_MARK = "demo-garage-owner"


def _numbers(kind: str) -> tuple[str, int, str]:
    """The number pattern and the validity of a licence kind, from the settings.

    Both come from the registry (``settings_registry``), not from a constant written here: the
    officers may change the pattern and the validity, and the demo licences follow the same
    rules as the real ones."""
    from apps.core import settings_registry, settings_store

    definition = settings_registry.get_def(f"LICENCE_NUMBER_PATTERN_{kind}")
    pattern = str(
        settings_store.get_value(f"LICENCE_NUMBER_PATTERN_{kind}")
        or (definition.default if definition is not None else "")
    )
    validity_definition = settings_registry.get_def(f"LICENCE_VALIDITY_{kind}")
    raw = (
        str(
            settings_store.get_value(f"LICENCE_VALIDITY_{kind}")
            or (validity_definition.default if validity_definition is not None else "")
        )
        .strip()
        .upper()
    )
    unit = raw[-1:] if raw else "M"
    amount = int(raw[:-1] or 0)
    return pattern, amount, unit


def _city_code() -> str:
    from apps.core import settings_store

    return str(settings_store.get_value("CITY_CODE") or "DSCC")


def _last_day(start: date, amount: int, unit: str) -> date:
    """The last valid day of a licence that starts on ``start`` (the licence engine's rule)."""
    if unit == "M":
        from apps.compliance.services import add_months

        return add_months(start, amount) - timedelta(days=1)
    return start + timedelta(days=max(amount - 1, 0))


def _number(pattern: str, year: int, sequence: int) -> str:
    """A licence number from the pattern, with the given sequence."""
    text = pattern.replace("{CITY}", _city_code()).replace("{YYYY}", str(year))
    match = re.search(r"\{SEQ(?::(\d+))?\}", text)
    if match is None:
        return text
    width = int(match.group(1) or 6)
    return text[: match.start()] + str(sequence).zfill(width) + text[match.end() :]


def _demo_owner(apps: Any) -> Any | None:
    """The person the demo places hold their licence under.

    One demo owner for all of them: the licence needs a person, and the demo places have no
    owner of their own. The person is found by its name, so the same one is reused."""
    Person = apps.get_model("person", "Person")
    person = Person.objects.filter(name_en="DEMO GARAGE OWNER").first()
    if person is not None:
        return person
    from apps.core import pii

    nid = "1990123456789"
    person = Person.objects.create(
        nid_hash=pii.nid_hash(nid),
        nid_encrypted=pii.encrypt(nid),
        nid_last4=nid[-4:],
        name_bn="নমুনা গ্যারেজ মালিক",
        name_en="DEMO GARAGE OWNER",
        father_name="নমুনা ব্যবসায়ী",
        mother_name="নমুনা মাতা",
        date_of_birth=date(1980, 1, 1),
        gender="MALE",
        mobile="01700000000",
    )
    return person


def adopt_places(apps: Any, today: date | None = None) -> int:
    """Give every **demo** garage and charging point that has no licence one. Returns how many.

    Only the sample places are adopted: the places that came in through the field-data import
    are real places of the city, and they earn their licence through the licence application
    (X7.2), not through a data migration."""
    Garage = apps.get_model("geo", "Garage")
    ChargingPoint = apps.get_model("geo", "ChargingPoint")
    Licence = apps.get_model("licensing", "Licence")
    LicenceEvent = apps.get_model("licensing", "LicenceEvent")
    QrToken = apps.get_model("fleet", "QrToken")
    ContentType = apps.get_model("contenttypes", "ContentType")
    today = today or timezone.localdate()

    garage_type, _ = ContentType.objects.get_or_create(app_label="geo", model="garage")
    charging_type, _ = ContentType.objects.get_or_create(app_label="geo", model="chargingpoint")

    owner = _demo_owner(apps)
    if owner is None:
        return 0

    made = 0
    for model, kind, subject_type in (
        (Garage, "GARAGE", garage_type),
        (ChargingPoint, "CHARGING", charging_type),
    ):
        pattern, amount, unit = _numbers(kind)
        # the sequence continues after the numbers that are already taken
        taken = _last_sequence(Licence, kind, pattern, today.year)
        for place in model.objects.filter(is_sample=True).order_by("created_at"):
            if Licence.objects.filter(
                kind=kind, subject_type=subject_type, subject_id=place.pk
            ).exists():
                continue  # the place already holds a licence
            taken += 1
            number = _number(pattern, today.year, taken)
            while Licence.objects.filter(licence_no=number).exists():
                taken += 1
                number = _number(pattern, today.year, taken)
            start = today
            until = _last_day(start, amount, unit)
            licence = Licence.objects.create(
                kind=kind,
                licence_no=number,
                holder_person_id=owner.pk,
                subject_type=subject_type,
                subject_id=place.pk,
                ward_id=place.ward_id,
                status="ACTIVE",
                issued_at=timezone.now(),
                valid_from=start,
                valid_until=until,
                legacy_reference=f"{LEGACY_PREFIX}{kind}:{place.pk}",
            )
            LicenceEvent.objects.create(licence=licence, type="ADOPTED", data={"from": MARK})
            QrToken.objects.create(
                target_type="LICENCE", target_id=licence.pk, token=secrets.token_urlsafe(16)
            )
            # the place carries the mirror of its licence's number and last day
            model.objects.filter(pk=place.pk).update(licence_no=number, licence_valid_to=until)
            made += 1
        # the demo licences are numbered by this module, not by
        # ``licensing.numbers.next_licence_no``, so the canonical series would hand the same
        # numbers out again to the first **real** licence of the year (the audit finding F1).
        # The counter is put past every number of this year that is taken.
        _advance_series(kind, pattern, today.year, taken)
    return made


def _series_key(kind: str, pattern: str, year: int) -> str:
    """The canonical series key of a licence kind (``LIC-GARAGE-2026`` when the pattern has a
    year, ``LIC-GARAGE`` when it has not) — the same key ``licensing.numbers`` uses."""
    return f"LIC-{kind}-{year}" if "{YYYY}" in pattern else f"LIC-{kind}"


def _advance_series(kind: str, pattern: str, year: int, sequence: int) -> None:
    """Move the canonical series of a kind past the numbers the adoption took.

    The demo licences are numbered by this module, not by ``licensing.numbers.next_licence_no``,
    so the series would hand the same numbers out again to the first real licence of the year.
    This puts the counter where it must be: the next number is one past the last taken. The
    counter is never moved back — a series that is already further on stays there."""
    from apps.core.models import NumberSequence

    key = _series_key(kind, pattern, year)
    with transaction.atomic():
        sequence_row, created = NumberSequence.objects.select_for_update().get_or_create(
            key=key, defaults={"next_value": sequence + 1}
        )
        if not created and sequence_row.next_value <= sequence:
            sequence_row.next_value = sequence + 1
            sequence_row.save(update_fields=["next_value", "updated_at"])


def _last_sequence(Licence: Any, kind: str, pattern: str, year: int) -> int:
    """The highest sequence already used for a kind **in that year** — the adopted numbers do
    not collide with the numbers of the same series.

    A pattern with a year counts from 1 every year, so only the numbers of that year count: a
    licence of last year must not push this year's numbers up."""
    numbers = Licence.objects.filter(kind=kind).values_list("licence_no", flat=True)
    match = re.search(r"\{SEQ(?::(\d+))?\}", pattern)
    width = int(match.group(1) or 6) if match else 6
    # the number up to the sequence: the prefix that decides which series the number belongs to
    prefix = pattern.replace("{CITY}", _city_code()).replace("{YYYY}", str(year))
    prefix = prefix[: match.start()] if match else prefix
    tail = re.compile(rf"^({re.escape(prefix)})(\d{{{width}}})$")
    highest = 0
    for number in numbers:
        found = tail.match(number or "")
        if found:
            highest = max(highest, int(found.group(2)))
    return highest


def forget_adopted(apps: Any) -> None:
    """Reverse: remove only the licences this module wrote (and their events and QR), and put
    the places' mirror columns back as they were."""
    Licence = apps.get_model("licensing", "Licence")
    LicenceEvent = apps.get_model("licensing", "LicenceEvent")
    QrToken = apps.get_model("fleet", "QrToken")
    Garage = apps.get_model("geo", "Garage")
    ChargingPoint = apps.get_model("geo", "ChargingPoint")

    rows = list(
        Licence.objects.filter(legacy_reference__startswith=LEGACY_PREFIX).values_list(
            "pk", "kind", "subject_id"
        )
    )
    ids = [pk for pk, _kind, _subject in rows]
    for model, kind in ((Garage, "GARAGE"), (ChargingPoint, "CHARGING")):
        model.objects.filter(pk__in=[subject for _pk, k, subject in rows if k == kind]).update(
            licence_no="", licence_valid_to=None
        )
    QrToken.objects.filter(target_type="LICENCE", target_id__in=ids).delete()
    LicenceEvent.objects.filter(licence_id__in=ids).delete()
    Licence.objects.filter(pk__in=ids).delete()
