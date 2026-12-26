"""X18 B-123: a field that carries one staff name gives it in the language of the request."""

import pytest
from django.utils import translation

from apps.iam.models import User
from apps.person.models import Person


@pytest.mark.parametrize(
    ("bn", "en", "lang", "shown"),
    [
        ("বেলাল মিয়া", "BELAL MIA", "bn", "বেলাল মিয়া"),
        ("বেলাল মিয়া", "BELAL MIA", "en", "BELAL MIA"),
        ("", "BELAL MIA", "bn", "BELAL MIA"),
        ("বেলাল মিয়া", "", "en", "বেলাল মিয়া"),
        ("", "", "bn", ""),
    ],
)
def test_the_name_follows_the_language_and_is_never_the_email(bn, en, lang, shown):
    user = User(email="someone@example.com", full_name_bn=bn, full_name_en=en)
    with translation.override(lang):
        assert user.shown_name == shown
    # an applicant's or an owner's name follows the same rule (B-137)
    with translation.override(lang):
        assert Person(name_bn=bn, name_en=en).shown_name == shown
