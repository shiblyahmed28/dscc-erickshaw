import pytest
from django.core.management import call_command
from django.utils import timezone


@pytest.fixture(autouse=True)
def _rules(db):
    """Rules (MIN_AGE, SLA, NID limit) and the working calendar (holidays move the SLA date)."""
    call_command("seed_rules", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user(
        "counter@dscc.local", "pw-12345-test", user_type="STAFF"
    )


@pytest.fixture
def seeded(masters):
    """The event catalogue, the templates and the rules: what the notification pages read.

    It needs the workflow factories (``masters``), so it is not automatic: only the tests that
    read the catalogue ask for it.
    """
    from django.core.management import call_command

    call_command("seed_templates", verbosity=0)


@pytest.fixture
def admin(django_user_model):
    """A DSCC administrator: holds ``notification.manage`` (the matrix) and the log permission."""
    from apps.iam import access
    from apps.iam.models import Role, UserRole

    user = django_user_model.objects.create_user(
        "matrix-admin@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    UserRole.objects.create(
        user=user, role=Role.objects.get(code="dscc_admin"), scope_type="ALL", scope_ids=[]
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def app(world):
    """An application that has been submitted (the applicant has a mobile and an email)."""
    from apps.workflow.tests.test_engine import submitted

    return submitted(world)
