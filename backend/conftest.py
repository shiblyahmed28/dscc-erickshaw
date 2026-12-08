import pytest
from django.core.cache import cache
from rest_framework.test import APIClient


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Every run of the suite starts from the **same** database.

    The suite's contract is: **a test seeds what it needs.** A file that needs the masters asks
    for them — the ``masters`` fixture of ``apps/workflow/tests/test_engine.py`` seeds the
    permissions, the roles and the approval policies, and the files that import it get them too.
    A file that does not ask (say ``apps/workflow/tests/test_api.py``) expects a bare database:
    its own comment says *"no policy is seeded in this module"*, and the application it files goes
    to ``UNDER_DSCC_VERIFICATION`` because there is no chain to walk.

    With ``addopts = "--ds=config.settings.test --reuse-db"`` the test database is **not** rebuilt
    between runs, so the rows a previous run left behind were inherited by the next one. A run
    that followed a seeding run therefore saw fifteen active approval policies where the test
    wanted none, and failed — the same tests, the same code, a different answer depending on what
    the run before had left in the database (X9.1).

    Flushing once, here, at the start of the session, gives every run the same baseline. It is
    **not** a "before each" wipe — that would hide what is really happening and would take the
    masters away from the tests that seed them for themselves. It happens **once**, before the
    first test, so the suite's own contract ("a test seeds what it needs") holds from the first
    test to the last.

    The flush is Django's own (``django.core.management.call_command("flush")``), the same one a
    ``TransactionTestCase`` does in its teardown.
    """
    from django.core.management import call_command
    from django.db import connection

    with django_db_blocker.unblock():
        name = connection.settings_dict["NAME"]
        # Never flush anything but a test database. An earlier version of this guard was an
        # autouse session fixture: in a run with no database test (a single unit-test file) the
        # connection still pointed at the **development** database, and the flush wiped its
        # roles, settings and applications. Wrapping ``django_db_setup`` runs it only when a test
        # database is really in use, and the name is checked as well.
        if not str(name).startswith("test_"):
            raise RuntimeError(f"refusing to flush {name!r}: not a test database")
        call_command("flush", verbosity=0, interactive=False)


@pytest.fixture(autouse=True)
def _single_origin_links(settings):
    """Tests run on one origin (PUBLIC_BASE_URL); the two portal origins of a dev stack (W1.3) come
    from the container environment and must not leak in. Tests of the split set them explicitly."""
    settings.CITIZEN_BASE_URL = ""
    settings.OFFICER_BASE_URL = ""


@pytest.fixture(autouse=True)
def _clean_cache():
    """Rules, calendar and JWKS caches must never leak between tests."""
    cache.clear()
    yield
    cache.clear()


#: What ``requests.post`` was before each test, for the guard below.
_REQUESTS_POST_BEFORE: list[object] = []


@pytest.fixture(autouse=True)
def _requests_post_at_setup():
    """Remember what ``requests.post`` was before the test, for the guard below.

    The check itself runs in ``pytest_runtest_teardown``: a fixture's teardown runs *before*
    ``monkeypatch`` puts its patches back, so an autouse fixture would see the patched function
    and blame a test that did the right thing.
    """
    import requests

    _REQUESTS_POST_BEFORE.append(getattr(requests, "post", None))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_teardown(item, nextitem):
    """The shared ``requests`` module must come out of every test as it went in.

    A test that replaces ``requests.post`` by hand and removes it again with ``del`` takes the
    attribute off the module for the rest of the session, and every later test that patches it
    breaks with an ``AttributeError`` (X9.1). ``monkeypatch`` puts it back; this guard says so if
    anything else does not.

    The check runs **after** the yield, so the test's own fixtures (and ``monkeypatch``) have
    already torn down: a test that did the right thing is not blamed.
    """
    import requests

    before = _REQUESTS_POST_BEFORE.pop() if _REQUESTS_POST_BEFORE else None
    yield
    now = getattr(requests, "post", None)
    if now is not before:
        raise AssertionError(
            f"the shared requests module was changed and not restored (requests.post) in "
            f"{item.nodeid}; use monkeypatch.setattr instead of assigning and deleting by hand"
        )


@pytest.fixture(autouse=True)
def _no_automatic_subscribers(request):
    """Approval issues the registration and a rejection makes its letter through event subscribers,
    and notifications are sent by another one (P3.4 to P3.6). With Celery eager in tests that would
    render PDFs and send mail after every event in unrelated tests, so tests do these by hand.
    ``@pytest.mark.automatic_issuance`` keeps the issuance and letter subscribers on,
    ``@pytest.mark.notifications`` keeps the notification subscribers on."""
    from apps.core import events
    from apps.notify import subscribers as notify_subscribers
    from apps.workflow import issuance, rejection

    keep_issuance = bool(request.node.get_closest_marker("automatic_issuance"))
    keep_notify = bool(request.node.get_closest_marker("notifications"))
    if not keep_issuance:
        events.unregister("application.approved", issuance.on_application_approved)
        events.unregister("application.rejected", rejection.on_application_rejected)
    if not keep_notify:
        notify_subscribers.unregister()
    yield
    events.subscriber("application.approved", asynchronous=True)(issuance.on_application_approved)
    events.subscriber("application.rejected", asynchronous=True)(rejection.on_application_rejected)
    notify_subscribers.register()


@pytest.fixture(autouse=True)
def _celery_join_flag():
    """Celery keeps "a task is running" in one process-wide flag, saved and restored around each
    eager task. That is not safe across threads: a test that runs eager tasks in parallel threads
    (the number and slot concurrency tests) can leave it set, and a later ``result.get()`` in the
    same worker then fails with "Never call result.get() within a task". Start every test clean."""
    from celery._state import _set_task_join_will_block

    _set_task_join_will_block(False)


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user_factory(db):  # type: ignore[no-untyped-def]
    """Placeholder until P1.2 adds proper factories; creates a user with sane defaults."""
    from apps.iam.models import User

    counter = {"n": 0}

    def make(**kwargs):  # type: ignore[no-untyped-def]
        counter["n"] += 1
        kwargs.setdefault("email", f"user{counter['n']}@example.com")
        kwargs.setdefault("password", "pass-12345-test")
        return User.objects.create_user(**kwargs)

    return make


@pytest.fixture
def grant(db):  # type: ignore[no-untyped-def]
    """``grant(user, "audit.view", ...)``: give a user a throw-away role holding those codes.

    ``scope_type``/``scope_ids`` narrow the assignment (default: all of DSCC); each call makes its
    own role, so one user can be given several roles with different scopes.
    """
    import itertools
    import uuid

    from apps.iam import access
    from apps.iam.enums import ScopeType
    from apps.iam.models import Permission, Role, RolePermission, UserRole
    from apps.iam.registry import PERMISSIONS

    counter = itertools.count(1)

    def make(user, *codes, scope_type=ScopeType.ALL, scope_ids=(), valid_from=None, valid_to=None):  # type: ignore[no-untyped-def]
        known = {p.code: p for p in PERMISSIONS}
        role = Role.objects.create(
            code=f"test_role_{next(counter)}_{uuid.uuid4().hex[:6]}",
            name_bn="পরীক্ষা",
            name_en="Test",
        )
        for code in codes:
            d = known[code]  # a typo in a test fails here, not silently
            perm, _ = Permission.objects.get_or_create(
                code=code,
                defaults={
                    "module": d.module,
                    "kind": d.kind,
                    "name_bn": d.name_bn,
                    "name_en": d.name_en,
                },
            )
            RolePermission.objects.create(role=role, permission=perm)
        assignment = UserRole.objects.create(
            user=user,
            role=role,
            scope_type=scope_type,
            scope_ids=list(scope_ids),
            valid_from=valid_from,
            valid_to=valid_to,
        )
        access.bump_user_version(user.pk)
        return assignment

    return make


def _staff_with_role(django_user_model, email, role_code):  # type: ignore[no-untyped-def]
    from django.core.management import call_command

    from apps.iam.models import Role, UserRole

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    from apps.iam.testing import organisation_for_role

    role = Role.objects.get(code=role_code)
    user = django_user_model.objects.create_user(
        email, "pw-12345-test", user_type="STAFF", organisation=organisation_for_role(role)
    )
    UserRole.objects.create(user=user, role=role)
    return user


@pytest.fixture
def admin_user(db, django_user_model):  # type: ignore[no-untyped-def]
    """An active staff user holding the seeded ``admin`` role (not a super administrator)."""
    return _staff_with_role(django_user_model, "admin.cfg@dscc.local", "dscc_admin")


@pytest.fixture
def super_admin_user(db, django_user_model):  # type: ignore[no-untyped-def]
    return _staff_with_role(django_user_model, "super.cfg@dscc.local", "super_admin")


@pytest.fixture
def pdf_html(monkeypatch):  # type: ignore[no-untyped-def]
    """The page behind every PDF rendered in the test (template name, HTML without the style).
    Bangla comes back reordered from a PDF's text layer, so the words are checked here."""
    from apps.core import pdf

    seen: list[tuple[str, str]] = []
    real = pdf.render_to_string

    def recording(template, context):  # type: ignore[no-untyped-def]
        html = real(template, context)
        seen.append((template, html.split("</style>")[-1]))
        return html

    monkeypatch.setattr(pdf, "render_to_string", recording)

    def latest(name: str) -> str:
        return next(html for template, html in reversed(seen) if template == f"pdf/{name}.html")

    return latest
