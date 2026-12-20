"""X18 B-002: Keycloak 26 refuses a person's name with brackets and similar signs (400,
``error-person-name-invalid-character``), so one such dev user stopped the whole seed."""

import re

import pytest

from apps.iam.management.commands.seed_dev_users import DEV_USERS

# Keycloak's PersonNameProhibitedCharactersValidator
PROHIBITED = re.compile(r"""[<>&"$%!#?§;*~/\\|^=\[\]{}()\x00-\x1f\x7f]""")


@pytest.mark.parametrize("name", [spec["name"] for spec in DEV_USERS])
def test_keycloak_accepts_the_name_of_every_dev_user(name):
    assert not PROHIBITED.search(name)
