"""Licence numbers and validity from the settings (X3.1, REVISION_X §7).

``LICENCE_NUMBER_PATTERN_<KIND>`` gives the number (``core.numbering.pattern_number``: one locked
series per kind, and per year when the pattern has ``{YYYY}``). ``LICENCE_VALIDITY_<KIND>`` is a
number and a unit, ``12M`` (months) or ``90D`` (days); the licence is valid up to the day before
the same date after that time, as registrations are.
"""

import re
from datetime import date, timedelta

from apps.core import numbering, settings_store
from apps.core.exceptions import BusinessRuleError

from .enums import LicenceKind

# how many taken numbers one issue may step over before it gives up
_SKIP_LIMIT = 1000
_VALIDITY = re.compile(r"([1-9][0-9]{0,3})([MD])")


def next_licence_no(kind: str, *, on: date) -> str:
    """The next number for ``kind``. Call inside ``transaction.atomic()``."""
    from .models import Licence

    pattern = str(settings_store.get_value(f"LICENCE_NUMBER_PATTERN_{LicenceKind(kind)}", on=on))
    # The series can lag behind the numbers already held: a licence recorded from the
    # administrator's data, or a demo licence adopted by a migration, was numbered outside it.
    # The number is checked against the table, so the first real licence never meets a taken one
    # (found by the X9.1 garage spec: the first garage licence of a database with demo licences).
    for _ in range(_SKIP_LIMIT):
        number = numbering.pattern_number(f"LIC-{kind}", pattern, year=on.year)
        if not Licence.objects.filter(licence_no=number).exists():
            return number
    raise BusinessRuleError.from_code("SEQUENCE_ERROR", data={"key": f"LIC-{kind}"})


def validity_of(kind: str, *, on: date) -> tuple[int, str]:
    """(amount, unit) of the kind's validity setting; unit ``M`` or ``D``. A MODEL licence has
    none (it follows its company licence)."""
    if kind == LicenceKind.MODEL:
        raise BusinessRuleError.from_code("LICENCE_KIND_INVALID")
    raw = str(settings_store.get_value(f"LICENCE_VALIDITY_{LicenceKind(kind)}", on=on) or "")
    match = _VALIDITY.fullmatch(raw.strip().upper())
    if match is None:
        raise BusinessRuleError.from_code("LICENCE_VALIDITY_INVALID")
    return int(match.group(1)), match.group(2)


def valid_until(kind: str, valid_from: date) -> date:
    """The last valid day of a licence of ``kind`` that starts on ``valid_from``."""
    from apps.compliance.services import add_months

    amount, unit = validity_of(kind, on=valid_from)
    if unit == "M":
        return add_months(valid_from, amount) - timedelta(days=1)
    return valid_from + timedelta(days=amount - 1)


def valid_from_for(kind: str, last_day: date) -> date:
    """The first day of a licence of ``kind`` whose last day is ``last_day`` (the reverse of
    ``valid_until``): used for a licence typed with only an end date (ADR-X31)."""
    from apps.compliance.services import add_months

    amount, unit = validity_of(kind, on=last_day)
    if unit == "M":
        return add_months(last_day + timedelta(days=1), -amount)
    return last_day - timedelta(days=amount - 1)
