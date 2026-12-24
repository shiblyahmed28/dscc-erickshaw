"""Officer flags that end when their cause is settled.

The flags are written at submit. "NID not verified", "citizen link not verified" and "no fitness
certificate yet" stop being true later; the other flags describe the submission and stay.
"""

from typing import Any

from django.db import transaction
from django.db.models import CharField, F, Func, Value

from .enums import Flag
from .models import Application


def _without(flag: str) -> Func:
    return Func(
        F("flags"),
        Value(str(flag), output_field=CharField()),
        function="array_remove",
        output_field=Application._meta.get_field("flags"),
    )


def settle_for_person(person_id: Any, flag: str) -> None:
    """Take ``flag`` off every application of the person, after the commit: the caller may hold
    the person row, and the applications are locked before the person elsewhere (rule 16)."""

    def run() -> None:
        Application.objects.filter(applicant_person_id=person_id, flags__contains=[flag]).update(
            flags=_without(flag)
        )

    transaction.on_commit(run)


def on_nid_verified(person: Any) -> None:
    settle_for_person(person.pk, Flag.NID_UNVERIFIED)
