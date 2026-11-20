"""Synthetic people. Every NID starts with ``999`` so a real one can never appear in tests or demos
(``test_factories.py`` proves it)."""

import itertools
from datetime import date
from typing import Any

from apps.person import services

SYNTHETIC_PREFIX = "999"
_counter = itertools.count(1)


def fake_nid(length: int = 10) -> str:
    """A unique 999… NID of ``length`` digits (never ends 0000: the mock fails those)."""
    while True:
        nid = SYNTHETIC_PREFIX + str(next(_counter)).zfill(length - len(SYNTHETIC_PREFIX))
        if not nid.endswith("0000"):
            return nid


def person_kwargs(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "nid": fake_nid(),
        "name_bn": "রহিম উদ্দিন",
        "name_en": "RAHIM UDDIN",
        "father_name": "Karim Uddin",
        "mother_name": "Rahima Begum",
        "date_of_birth": date(1990, 5, 1),
        "gender": "MALE",
        "mobile": "01712344521",
    }
    base.update(over)
    return base


def make_person(actor: Any, **over: Any):
    return services.create_person(actor=actor, **person_kwargs(**over))
