"""The driving licence application form (X6.1): the sections ``personal`` and ``address`` of
``Application.form_data["sections"]`` for the learner permit.

``clean_sections`` runs at every save: a section may be saved half filled, but what is in it must
be right (a name, a mobile, an address). ``check_complete`` runs at submit and at resubmit: both
sections, every required field, the documents the settings ask for, and the minimum age
(``DL_MIN_AGE``).

The age is read from the person's own date of birth (``Person.date_of_birth``), never from the
digits of the NID. The date of birth itself is the applicant's own business (the portal already
asks for it at sign-up), so the form does not carry it.
"""

import re
from typing import Any

from rest_framework import serializers as s

from apps.core.exceptions import BusinessRuleError
from apps.iam.contact import ContactError, normalise_mobile

SECTIONS = ("personal", "address")


def _mobile(value: str) -> str:
    try:
        normalised = normalise_mobile(value)
    except ContactError:
        raise s.ValidationError("mobile") from None
    return "0" + normalised[4:] if normalised else ""


class _Text(s.CharField):
    def __init__(self, length: int = 200, **kw: Any) -> None:
        super().__init__(max_length=length, **kw)


class PersonalSection(s.Serializer[Any]):
    """What the applicant writes about themselves (the NID is the portal's own)."""

    name_bn = _Text(150)
    name_en = _Text(150)
    father_name = _Text(150)
    mother_name = _Text(150)
    mobile = _Text(20)
    email = s.EmailField(max_length=254, required=False, allow_blank=True)
    blood_group = s.ChoiceField(choices=("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"))

    def validate_mobile(self, value: str) -> str:
        return _mobile(value)


class AddressSection(s.Serializer[Any]):
    """Where the applicant lives (the licence states it)."""

    address = _Text(500)
    ward = _Text(120)
    thana = _Text(120)
    district = _Text(120)
    post_code = _Text(10)

    def validate_post_code(self, value: str) -> str:
        """Four digits, in either script ("abc" was saved and sent, B-149)."""
        if value and not re.fullmatch(r"\d{4}", value):
            raise s.ValidationError("post_code")
        return value


def _invalid(errors: Any) -> BusinessRuleError:
    """One refusal naming the fields that are wrong (``data.fields``), never their values."""
    names: list[str] = []

    def walk(prefix: str, node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(f"{prefix}.{key}" if prefix else str(key), value)
        elif isinstance(node, list) and any(isinstance(v, dict) for v in node):
            for index, value in enumerate(node):
                walk(f"{prefix}.{index}", value)
        elif node:
            names.append(prefix)

    walk("", errors)
    return BusinessRuleError.from_code("DL_FORM_INVALID", data={"fields": sorted(names)})


def _validated(serializer: s.Serializer[Any], section: str) -> Any:
    if not serializer.is_valid():
        raise _invalid({section: serializer.errors})
    return serializer.validated_data


_CLEANERS = {
    "personal": lambda data, complete: _validated(
        PersonalSection(data=data, partial=not complete), "personal"
    ),
    "address": lambda data, complete: _validated(
        AddressSection(data=data, partial=not complete), "address"
    ),
}


def clean_sections(sections: dict[str, Any], application: Any = None) -> dict[str, Any]:
    """The sections of one save, checked and ready to store (each replaces its stored one).

    The age is checked here too, so the applicant is told at once that they are too young (the
    submit refuses it anyway). The flag it leaves on the application is what the officer reads
    later; it is written here, in a save of its own, because the submit's refusal rolls back
    everything the submit itself wrote."""
    from . import services

    unknown = sorted(set(sections) - set(SECTIONS))
    if unknown:
        raise _invalid({name: ["unknown"] for name in unknown})
    cleaned = {name: dict(_CLEANERS[name](data, complete=False)) for name, data in sections.items()}
    if application is not None and services.too_young(application):
        services.raise_flag(application, services.AGE_FLAG)
    return cleaned


def check_complete(sections: dict[str, Any], application: Any = None) -> None:
    """Refuse a submit unless the stored form is whole and still allowed."""
    from . import services

    missing = [name for name in SECTIONS if not sections.get(name)]
    if missing:
        raise BusinessRuleError.from_code("DL_FORM_INCOMPLETE", data={"sections": missing})
    _CLEANERS["personal"](sections["personal"], complete=True)
    _CLEANERS["address"](sections["address"], complete=True)
    services.assert_eligible(application)
