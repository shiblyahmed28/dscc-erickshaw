import json
import logging
import re

import pytest
from django.core.management import call_command

# Every NID in tests is synthetic and starts with 999 (factories.py): a 10, 13 or 17 digit run
# starting with 999 in a log line or an audit row is a leaked NID.
LEAK = re.compile(r"(?<!\d)999(?:\d{7}|\d{10}|\d{14})(?!\d)")


@pytest.fixture(autouse=True)
def _rules(db):
    """MIN_AGE / MIN_DRIVER_AGE come from the rule table, so seed it."""
    call_command("seed_rules", verbosity=0)


@pytest.fixture(autouse=True)
def _no_plain_nid_leak(caplog, db):
    """After every person test: no plain NID in any log line or audit row (AGENTS.md rule 2)."""
    caplog.set_level(logging.DEBUG)
    yield
    from apps.core.models import AuditLog

    found = LEAK.findall(caplog.text)
    for row in AuditLog.objects.all():
        blob = json.dumps([row.entity_id, row.before, row.after, row.user_agent], default=str)
        found += LEAK.findall(blob)
    assert not found, f"a plain NID reached the logs or the audit trail ({len(found)} hit(s))"
