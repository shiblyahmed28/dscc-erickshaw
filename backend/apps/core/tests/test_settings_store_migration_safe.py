"""X18 B-001: a data migration reads settings before every user column exists."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.core import settings_store


@pytest.mark.django_db
def test_reading_a_setting_does_not_touch_the_user_table():
    with CaptureQueriesContext(connection) as queries:
        settings_store.get_value("CITY_CODE")
    assert queries.captured_queries
    assert not any("iam_user" in q["sql"] for q in queries.captured_queries)
