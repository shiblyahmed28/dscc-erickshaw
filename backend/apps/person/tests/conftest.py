import json
import logging
import re

import pytest
from django.core.management import call_command

# A plain NID in a log line or a stored audit row is a leak (AGENTS.md rule 2; ADR-X01 shows it in
# full on screens, but audit rows keep it sealed). The guard knows every NID the test stored, so it
# works for realistic NIDs (ADR-X02) as well as the 999… ones the factories make; the 999 pattern
# also catches a number that was typed but never stored.
LEAK = re.compile(r"(?<!\d)999(?:\d{7}|\d{10}|\d{14})(?!\d)")


@pytest.fixture(autouse=True)
def _rules(db):
    """MIN_AGE / MIN_DRIVER_AGE come from the rule table, so seed it."""
    call_command("seed_rules", verbosity=0)


def stored_nids() -> set[str]:
    """Every plain NID held (encrypted) by a person or a staff profile right now."""
    from apps.core import pii
    from apps.iam.models import StaffProfile
    from apps.person.models import Person

    found: set[str] = set()
    for model in (Person, StaffProfile):
        for blob in model.objects.exclude(nid_encrypted=None).values_list(
            "nid_encrypted", flat=True
        ):
            if blob:
                found.add(pii.decrypt(bytes(blob)))
    return found


def leaks(text: str, nids: set[str]) -> list[str]:
    hits = LEAK.findall(text)
    hits += [n for n in nids if re.search(rf"(?<!\d){n}(?!\d)", text)]
    return hits


@pytest.fixture(autouse=True)
def _no_plain_nid_leak(caplog, db):
    """After every person test: no plain NID in any log line or audit row (AGENTS.md rule 2)."""
    caplog.set_level(logging.DEBUG)
    yield
    from apps.core.models import AuditLog

    nids = stored_nids()
    found = leaks(caplog.text, nids)
    for row in AuditLog.objects.all():
        blob = json.dumps(
            [row.entity_id, row.before, row.after, row.user_agent], default=str, ensure_ascii=False
        )
        found += leaks(blob, nids)
    assert not found, f"a plain NID reached the logs or the audit trail ({len(found)} hit(s))"
