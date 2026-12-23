"""G-018: every refusal of the account desk has a test that fails if the check is removed."""

from types import SimpleNamespace

import pytest

from apps.citizen import account_admin
from apps.core.tests.refusals import refused

pytestmark = pytest.mark.django_db


def test_a_change_needs_a_reason_and_a_login():
    refused("CITIZEN_ACCOUNT_REASON_REQUIRED", account_admin._reason, "   ")
    refused("CITIZEN_ACCOUNT_NO_LOGIN", account_admin._login_id, SimpleNamespace(keycloak_sub=""))


def test_an_edit_that_changes_nothing_is_refused(monkeypatch):
    monkeypatch.setattr(account_admin, "_spend_change", lambda actor: None)
    refused(
        "CITIZEN_ACCOUNT_NO_CHANGE",
        account_admin._edit_profile,
        actor=None,
        user=None,
        name_bn="  ",
    )
