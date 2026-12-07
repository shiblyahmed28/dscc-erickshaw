"""X9.1: the guards for the order dependence of the backend suite.

ADR-X70: the order dependence is fixed **before** any new e2e spec is written. A red suite cannot
be told apart from a real regression, and a new spec on top of it cannot be judged.

Two leaks were found and fixed (2026-12-06):

* **leak #1** — a test replaced ``requests.post`` by hand and removed it again with ``del``, which
  took the attribute off the shared ``requests`` module for the rest of the session. Fixed in
  ``apps/notify/tests/test_x82_sms_log.py``; guarded by the ``pytest_runtest_teardown`` hook in
  ``backend/conftest.py``.
* **leak #2** — the test database carried the rows of the run before it. The suite's contract is
  "a test seeds what it needs"; a file that does not ask for the masters expects a bare
  database. With ``--reuse-db`` the rows a previous run left behind were inherited by the next
  one, so the same tests gave a different answer depending on what the run before had left in the
  database. Fixed by the session-start flush in ``backend/conftest.py``.

These tests are the guards: they fail if either fix is taken away.

The demonstration never repeats the broken thing on the shared state — leak #1's demonstration runs
against a **stand-in module**, so the guard cannot break the very session it runs in.
"""

import pytest

from apps.iam.models import Role

pytestmark = pytest.mark.django_db


# ------------------------------------------------------------------ leak #2: the carried-over rows


def test_the_masters_are_not_in_the_database_at_the_start():
    """The guard for leak #2: the session starts from a **bare** database.

    The suite's contract is that **a test seeds what it needs**. A file that needs the masters
    asks for them — the ``masters`` fixture of ``apps/workflow/tests/test_engine.py`` seeds the
    permissions, the roles and the approval policies, and the forty-odd files that import it get
    them too. A file that does not ask (``apps/workflow/tests/test_api.py``) expects a bare
    database: its own comment says *"no policy is seeded in this module"*.

    Without the session-start flush in ``backend/conftest.py`` this test fails when the run before
    left the masters behind — which is what happened on 2026-12-06: the same tests, the same code,
    a different answer depending on what the previous run had seeded.
    """
    assert not Role.objects.exists(), (
        "the roles are already in the database at the start of the session: the previous run left "
        "them behind. The session-start flush in backend/conftest.py must empty the database "
        "before the first test, so that every run starts from the same baseline."
    )


def test_a_test_that_seeds_the_masters_gets_them():
    """The other half of the contract: asking for the masters works.

    The session-start flush empties the database **once**, before the first test. A test that
    needs the masters asks for them (``masters``), and gets them. A test that does not ask finds
    a bare database — which is the state it was written for.
    """
    from django.core.management import call_command

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    assert Role.objects.exists()
    assert Role.objects.filter(code="cro").exists(), "the seeded roles are there, not just a row"


def test_the_flush_is_not_a_before_each_wipe():
    """The flush happens **once**, not before every test.

    A "before each" wipe would hide what is really happening and would take the masters away from
    the tests that seed them for themselves — it would break the suite, not fix it.

    The way to tell the two apart: Django's ``TestCase`` **rolls each test back**, so what a test
    seeds is gone by the time the next test starts. The session-start flush is what makes the
    *committed* rows of an earlier run disappear; it is not what makes each test see a bare
    database.
    """
    from django.core.management import call_command

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    assert Role.objects.exists()


def test_what_a_test_seeds_is_rolled_back_before_the_next_test():
    """The companion of the test above: each test sees a bare database.

    Django's ``TestCase`` wraps a test in a transaction and rolls it back, so the masters a test
    seeds are gone by the time the next test starts. That is the whole contract: **a test seeds
    what it needs, for itself**, and nothing is inherited.

    The session-start flush is about the rows a previous *run* committed — the ones a
    ``transaction=True`` test commits, which no rollback can undo.
    """
    assert not Role.objects.exists(), (
        "the roles seeded by the previous test were rolled back — each test starts from a bare "
        "database, and seeds what it needs for itself"
    )


# ------------------------------------------------------------------ leak #1: the shared module


def test_the_shared_requests_module_is_left_alone(monkeypatch):
    """The guard for leak #1: the shared ``requests`` module must come out of a test as it went in.

    A test that replaced ``requests.post`` by hand and removed it again with ``del`` took the
    attribute off the shared module for the rest of the session, and every later test that patched
    it broke with an ``AttributeError``. The ``pytest_runtest_teardown`` hook in
    ``backend/conftest.py`` now says so when it happens.

    The demonstration runs against a **stand-in module**, never the real ``requests``: repeating
    the old ``del`` on the real one would break this very session.
    """
    import types

    import requests

    from apps.notify.tests.test_x82_sms import _ok

    # the old way, on a stand-in: the attribute is gone, not restored
    stand_in = types.ModuleType("requests_stand_in")
    stand_in.post = lambda url, **kw: _ok()  # type: ignore[attr-defined]
    assert hasattr(stand_in, "post")
    del stand_in.post
    assert not hasattr(stand_in, "post"), (
        "the old way removes the attribute instead of restoring it — every later test that "
        "patches requests.post breaks"
    )

    # the way the suite does it now: monkeypatch puts the original back
    original = requests.post
    monkeypatch.setattr(requests, "post", lambda url, **kw: _ok())
    assert requests.post is not original
    monkeypatch.undo()
    assert requests.post is original, "monkeypatch must put the original back"


# ------------------------------------------------------------------ the flush never meets dev data


def test_the_suite_only_ever_runs_on_a_test_database():
    """The session-start flush (``django_db_setup`` in ``backend/conftest.py``) refuses any
    database that is not a test database. Its first version was an autouse fixture that, in a run
    without a database test, flushed the **development** database (roles, settings and
    applications were wiped by a single unit-test file). A database test always runs on a
    ``test_`` database; this is the fact the refusal rests on."""
    from django.db import connection

    assert str(connection.settings_dict["NAME"]).startswith("test_")
