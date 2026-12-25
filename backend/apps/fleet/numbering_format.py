# ruff: noqa: RUF002
"""The registration (plate) number format, set in Settings (R5.1).

A number is ``[city prefix][sep][zone part][sep][ward, 2 digits][sep][serial, 5 digits]``, for
example ``ঢাকা দক্ষিণ-ক-০৭-০০০০১`` / ``Dhaka South-KA-07-00001``. The serial comes from one
sequence for the whole of DSCC (``REG-SERIAL``) and is taken inside the issuance transaction. The
settings live in ``core_setting`` (group ``number_format``); a change only affects registrations
issued afterwards because every registration stores the number it was issued with. Pure
formatting functions take the settings as an argument and touch no database.
"""

import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, city, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits
from apps.core.models import NumberSequence

GROUP = "number_format"
KEY = "FORMAT"
LABEL_KEY = "REG_NUMBER_LABEL_BN"
DEFAULT_LABEL_BN = "ই-রিকশা নিবন্ধন নম্বর"
SERIAL_SEQUENCE = "REG-SERIAL"
ZONE_MODES = ("BANGLA_LETTER", "ZONE_NUMBER", "FIXED", "NONE")
SEPARATORS = ("-", "/", " ", ".", "")
WARD_DIGITS = 2
MAX_NUMBER_LENGTH = 40  # fleet_registration.plate_no_bn / plate_no_en


@dataclass(frozen=True)
class NumberFormat:
    use_city_prefix: bool = True
    city_prefix_bn: str = ""  # empty here: ``default_format`` fills it from PLATE_CITY_BN (X2.5)
    city_prefix_en: str = ""
    zone_part_mode: str = "BANGLA_LETTER"
    zone_fixed_bn: str = "ই"
    zone_fixed_en: str = "E"
    separator: str = "-"
    serial_digits: int = 5

    @property
    def serial_limit(self) -> int:
        return 10**self.serial_digits - 1


def default_format() -> NumberFormat:
    """The format when nothing is stored: the plate prefix is the city's (settings ``PLATE_CITY_BN``
    and ``PLATE_CITY_EN``, X2.5). A format saved in the editor keeps its own prefix."""
    c = city.get_city()
    return NumberFormat(city_prefix_bn=c.plate_bn, city_prefix_en=c.plate_en)


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def get_format(on: date | None = None) -> NumberFormat:
    row = settings_store.row(KEY, on)
    stored = row.value if row is not None else {}
    known = {k: v for k, v in stored.items() if k in NumberFormat.__dataclass_fields__}
    return NumberFormat(**{**asdict(default_format()), **known})


def get_label_bn() -> str:
    row = settings_store.row(LABEL_KEY)
    return str(row.value.get("v")) if row is not None and row.value.get("v") else DEFAULT_LABEL_BN


def validate(data: dict[str, Any]) -> NumberFormat:
    fmt = NumberFormat(**{**asdict(default_format()), **data})
    if fmt.zone_part_mode not in ZONE_MODES:
        raise _err("NUMBER_FORMAT_INVALID", field="zone_part_mode")
    if fmt.separator not in SEPARATORS:
        raise _err("NUMBER_FORMAT_INVALID", field="separator")
    if not 3 <= int(fmt.serial_digits) <= 8:
        raise _err("NUMBER_FORMAT_INVALID", field="serial_digits")
    if fmt.use_city_prefix and not (fmt.city_prefix_bn.strip() and fmt.city_prefix_en.strip()):
        raise _err("NUMBER_FORMAT_INVALID", field="city_prefix")
    if fmt.zone_part_mode == "FIXED" and not (
        fmt.zone_fixed_bn.strip() and fmt.zone_fixed_en.strip()
    ):
        raise _err("NUMBER_FORMAT_INVALID", field="zone_fixed")
    fmt = NumberFormat(**{**asdict(fmt), "serial_digits": int(fmt.serial_digits)})
    longest = format_number(
        fmt,
        letter_bn="ক" * 4,
        letter_en="K" * 4,
        zone_number=99,
        ward_number=99,
        serial=fmt.serial_limit,
    )
    if max(len(x) for x in longest) > MAX_NUMBER_LENGTH:  # the column of the stored number
        raise _err("NUMBER_FORMAT_INVALID", field="length")
    used = NumberSequence.objects.filter(key=SERIAL_SEQUENCE).values_list("next_value", flat=True)
    if used and fmt.serial_limit < used[0]:  # serials already given out must still fit
        raise _err("NUMBER_FORMAT_INVALID", field="serial_digits")
    return fmt


def save_format(
    *,
    actor: Any,
    data: dict[str, Any],
    label_bn: str | None = None,
    effective_from: date | None = None,
    request: Any = None,
) -> NumberFormat:
    """Change the format from ``effective_from`` (a later day) or, without a date, from today. A
    later start keeps today's format until then; each change is a version with its history."""
    today = timezone.localdate()
    if effective_from is not None and effective_from < today:
        raise BusinessRuleError.from_code("SETTING_DATE_INVALID")
    later = effective_from is not None and effective_from > today
    before = {**asdict(get_format()), "label_bn": get_label_bn()}
    fmt = validate({**asdict(get_format()), **data})
    reason = "Settings → Registration number"
    with transaction.atomic():
        if later and effective_from is not None:
            settings_store.schedule(
                KEY,
                asdict(fmt),
                start=effective_from,
                group=GROUP,
                base_value=asdict(get_format()),
                actor=actor,
                reason=reason,
            )
        else:
            settings_store.save_current(KEY, asdict(fmt), group=GROUP, actor=actor, reason=reason)
        if label_bn is not None:
            if not label_bn.strip():
                raise _err("NUMBER_FORMAT_INVALID", field="label_bn")
            label_value = {"v": label_bn.strip()}
            if later and effective_from is not None:
                settings_store.schedule(
                    LABEL_KEY,
                    label_value,
                    start=effective_from,
                    group=GROUP,
                    base_value={"v": get_label_bn()},
                    actor=actor,
                    reason=reason,
                )
            else:
                settings_store.save_current(
                    LABEL_KEY, label_value, group=GROUP, actor=actor, reason=reason
                )
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="fleet.number_format",
            entity_id="number_format",
            before=before,
            after={
                **asdict(fmt),
                "label_bn": label_bn.strip() if label_bn else get_label_bn(),
                "effective_from": (effective_from or today).isoformat(),
            },
            request=request,
        )
    return fmt


# ------------------------------------------------------------------ formatting (pure)


def zone_part(
    fmt: NumberFormat, *, letter_bn: str, letter_en: str, zone_number: int | None
) -> tuple[str, str]:
    mode = fmt.zone_part_mode
    if mode == "BANGLA_LETTER":
        return letter_bn, letter_en.upper()
    if mode == "ZONE_NUMBER":
        number = str(zone_number) if zone_number else "0"
        return bn_digits(number), number
    if mode == "FIXED":
        return fmt.zone_fixed_bn, fmt.zone_fixed_en.upper()
    return "", ""


def format_number(
    fmt: NumberFormat,
    *,
    letter_bn: str,
    letter_en: str,
    zone_number: int | None,
    ward_number: int,
    serial: int,
) -> tuple[str, str]:
    """(Bangla, English) number: Bangla digits in the first, ASCII digits in the second."""
    z_bn, z_en = zone_part(fmt, letter_bn=letter_bn, letter_en=letter_en, zone_number=zone_number)
    ward = f"{int(ward_number):0{WARD_DIGITS}d}"
    ser = f"{int(serial):0{fmt.serial_digits}d}"
    bn_parts = [
        fmt.city_prefix_bn if fmt.use_city_prefix else "",
        z_bn,
        bn_digits(ward),
        bn_digits(ser),
    ]
    en_parts = [fmt.city_prefix_en if fmt.use_city_prefix else "", z_en, ward, ser]
    join = fmt.separator
    return (
        join.join(p for p in bn_parts if p),
        join.join(p for p in en_parts if p),
    )


def next_serial(fmt: NumberFormat) -> int:
    """The next global serial, inside the caller's transaction. Refuses beyond the width of the
    serial: widen ``serial_digits`` in Settings (the failed attempt rolls the number back)."""
    from apps.core import numbering

    serial = numbering.next_value(SERIAL_SEQUENCE)
    if serial > fmt.serial_limit:
        raise _err("REG_SERIAL_EXHAUSTED", limit=fmt.serial_limit)
    return serial


# ------------------------------------------------------------------ search

_BN_TO_EN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_EN_TO_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_SPLIT = re.compile("[\\-/.\\u2010-\\u2015\\u2212_\\s]+")


def search_tokens(text: str) -> tuple[list[str], list[str]]:
    """Tokens of a search term for the English and the Bangla number: the separator, the digit
    script and the case do not matter, and a part of a number matches (``07-00001``, ``ক ০৭``)."""
    parts = [p for p in _SPLIT.split(text.strip()) if p]
    en = [p.translate(_BN_TO_EN).upper() for p in parts]
    bn = [p.translate(_EN_TO_BN) for p in parts]
    return en, bn


def looks_like_number(text: str) -> bool:
    """A term with two or more parts of letters/digits, at least one of them digits: it is read as
    a registration number, not as a chassis number (``গ ০০০১``, ``GA-07-00001``, ``07 00001``)."""
    en, _ = search_tokens(text)
    if len(en) < 2 or len(en) > 5:
        return False
    # a Bangla vowel sign (as in ঢাকা) is a mark, not a letter: ``isalnum`` alone refuses the word
    return any(t.isdigit() for t in en) and all(
        len(t) <= 12 and all(c.isalnum() or unicodedata.category(c)[0] == "M" for c in t)
        for t in en
    )
