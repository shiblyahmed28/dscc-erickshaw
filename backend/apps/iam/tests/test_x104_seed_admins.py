"""X10.4 (ADR-X97): the seeded administrators come from the environment; their password is temporary
and set once, unless DEMO_KEEP_PASSWORDS keeps the ``.env`` value in force."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.iam import keycloak_admin
from apps.iam.models import User, UserRole

from .conftest import kc  # noqa: F401  (the Keycloak double)

pytestmark = pytest.mark.django_db
PASSWORD = "Seeded-Pass-2026"
DSCC, POLICE, ROOT = "admin2@dscc.example", "police2@dscc.example", "root2@dscc.example"


@pytest.fixture
def env(monkeypatch, settings):
    settings.DEMO_KEEP_PASSWORDS = False
    settings.SUPER_ADMIN_EMAIL = ROOT
    for name, value in (
        ("SUPER_ADMIN_EMAIL", ROOT),
        ("SUPER_ADMIN_PASSWORD", PASSWORD),
        ("DSCC_ADMIN_EMAIL", DSCC),
        ("DSCC_ADMIN_PASSWORD", PASSWORD),
        ("POLICE_ADMIN_EMAIL", POLICE),
        ("POLICE_ADMIN_PASSWORD", PASSWORD),
    ):
        monkeypatch.setenv(name, value)
    return monkeypatch


def run(command: str, **options) -> str:
    out = StringIO()
    call_command(command, stdout=out, **options)
    return out.getvalue()


def exists(fake) -> None:
    """The double does not remember what it created: say the three logins are at Keycloak now."""
    for number, email in enumerate((DSCC, POLICE, ROOT)):
        fake.existing[email] = {"id": f"kc-{number}"}


def roles(email: str) -> list[str]:
    return list(UserRole.objects.filter(user__email=email).values_list("role__code", flat=True))


def test_the_admins_are_made_with_their_roles_and_a_temporary_password(env, kc):  # noqa: F811
    out = run("seed_org_admins") + run("seed_super_admin")
    assert roles(DSCC) == ["dscc_admin"] and roles(POLICE) == ["police_admin"]
    assert roles(ROOT) == ["super_admin"]
    organisation = User.objects.get(email=POLICE).organisation
    assert organisation is not None and organisation.kind == "POLICE"
    creates = [kwargs for _, _, kwargs in kc.calls if "temporary_password" in kwargs]
    assert [c["temporary_password"] for c in creates] == [PASSWORD] * 3
    assert all("UPDATE_PASSWORD" in c["required_actions"] for c in creates)
    assert PASSWORD not in out


def test_a_second_run_leaves_the_chosen_password_alone(env, kc):  # noqa: F811
    run("seed_org_admins")
    run("seed_super_admin")
    exists(kc)
    kc.calls.clear()
    run("seed_org_admins")
    run("seed_super_admin")
    assert "reset_password" not in kc.names()
    assert len(roles(DSCC)) == 1


def test_kept_passwords_follow_the_env_every_run(env, kc, settings):  # noqa: F811
    run("seed_org_admins")
    exists(kc)
    settings.DEMO_KEEP_PASSWORDS = True
    kc.calls.clear()
    run("seed_org_admins")
    assert kc.names().count("reset_password") == 2


def test_a_kept_password_the_account_already_has_does_not_stop_the_start(
    env,
    kc,  # noqa: F811
    settings,
    monkeypatch,
):
    """The realm refuses a password used before; the seed runs again at every start."""
    settings.DEMO_KEEP_PASSWORDS = True
    run("seed_org_admins")
    exists(kc)
    lifted: list[list[str]] = []

    def refuse(*args, **kwargs):
        raise keycloak_admin.KeycloakAdminError(
            "no", status=400, code=keycloak_admin.PASSWORD_USED_BEFORE
        )

    monkeypatch.setattr(keycloak_admin, "reset_password", refuse)
    monkeypatch.setattr(
        keycloak_admin,
        "get_user",
        lambda user_id: {"requiredActions": ["UPDATE_PASSWORD", "CONFIGURE_TOTP"]},
    )
    monkeypatch.setattr(
        keycloak_admin, "set_required_actions", lambda user_id, actions: lifted.append(actions)
    )
    out = run("seed_org_admins")
    assert "refuses one used before" in out and PASSWORD not in out
    assert lifted == [["CONFIGURE_TOTP"]] * 2


def test_any_other_refusal_of_a_password_still_stops_the_seed(
    env,
    kc,  # noqa: F811
    settings,
):
    settings.DEMO_KEEP_PASSWORDS = True
    run("seed_org_admins")
    exists(kc)
    kc.fail.add("reset_password")
    with pytest.raises(CommandError, match="Keycloak error"):
        run("seed_org_admins")


def test_reset_password_sets_it_once(env, kc):  # noqa: F811
    run("seed_super_admin")
    exists(kc)
    kc.calls.clear()
    run("seed_super_admin", reset_password=True)
    assert kc.names().count("reset_password") == 1


def test_an_unset_pair_is_skipped_and_a_short_password_refused(env, kc):  # noqa: F811
    env.setenv("POLICE_ADMIN_PASSWORD", "")
    run("seed_org_admins")
    assert roles(DSCC) and not User.objects.filter(email=POLICE).exists()
    env.setenv("DSCC_ADMIN_PASSWORD", "short")
    with pytest.raises(CommandError, match="at least"):
        run("seed_org_admins")
