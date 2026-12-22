# ruff: noqa: F811
"""X8.1: the reports count the licence applications (ADR-X61, paying ADR-X32's debt).

ADR-X32 said: *"Reports and dashboards do not count licence applications yet (X8.1)."* These
tests are that promise kept:

- a licence application is in the applications dataset and in the dashboard's numbers;
- its state lands in the right bucket — a licence chain's own words, not the registration's;
- its **clock** is read where the licence chain keeps it — the open task's ``due_on``, because
  the licence chain writes no ``Application.sla_due_on`` — so a past deadline is a breach.
"""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.finance import invoices
from apps.person.tests.factories import make_person
from apps.reports import filters, selectors
from apps.workflow import licence_apps
from apps.workflow.enums import ApplicationState, ApplicationType, TaskStatus
from apps.workflow.models import ApprovalTask
from apps.workflow.tests.test_engine import person, world  # noqa: F401

pytestmark = pytest.mark.django_db
S = ApplicationState
MFR = ApplicationType.MANUFACTURER_LICENCE


def f(**params):
    return filters.parse({"period": "30d", **params})


@pytest.fixture(autouse=True)
def _policies(db):
    """The reports' conftest seeds the rules, the fees and the calendar; the licence chain needs
    the policies too."""
    call_command("seed_policies", verbosity=0)


@pytest.fixture
def admin(person):
    from apps.iam.enums import ScopeType

    return person("super_admin", scope=ScopeType.ALL)


@pytest.fixture
def citizen(django_user_model, admin):
    from apps.person.tests.factories import person_kwargs

    person_ = make_person(admin, **person_kwargs(name_bn="তানভীর আহসান", name_en="TANVIR AHSAN"))
    return django_user_model.objects.create_user(
        "tanvir@example.com", None, user_type="CITIZEN", person=person_
    )


def licence_app(admin, citizen, *, started=False):
    """A licence application opened and paid for: the form is open.

    With ``started`` it is **submitted** the way ``licence_apps.submit`` submits it — the
    submitted time is set and the policy is copied onto it, so the chain's first officer task is
    open. The chain's own submit needs the whole form and the papers (the manufacturer form's
    sections), which the report does not care about; the rows the report reads are the same.
    """
    app = licence_apps.create(actor=citizen, type=MFR, applicant=citizen.person)
    for invoice in app.invoices.filter(status="UNPAID"):
        invoices.mock_pay(actor=admin, invoice_id=invoice.pk)
    app.refresh_from_db()
    if started:
        from apps.workflow import engine

        app.submitted_at = timezone.now()
        app.save(update_fields=["submitted_at"])
        assert engine.start_workflow(app=app, actor=citizen) is True
        app.refresh_from_db()
    return app


def open_task(app):
    """The application's open task."""
    return ApprovalTask.objects.get(application=app, status=TaskStatus.PENDING)


# ------------------------------------------------------------------ the counting


def test_a_licence_application_is_counted_in_the_applications_dataset(admin, citizen):
    """The dataset no longer leaves the licence applications out (ADR-X32's debt)."""
    from apps.reports import datasets

    app = licence_app(admin, citizen, started=True)
    rows = datasets.rows_applications(admin, {"filters": {}, "period": {"period": "30d"}})
    assert app.application_no in {r["application_no"] for r in rows}


def test_a_licence_application_is_in_the_dashboards_applications(admin, citizen):
    """The dashboard's queryset counts it too — the two cannot disagree."""
    app = licence_app(admin, citizen)
    ids = {a.pk for a in selectors.application_qs(admin, f())}
    assert app.pk in ids


def test_the_applications_report_names_the_module_the_row_belongs_to(admin, citizen):
    """X8.1's module filter needs the module on the row (ADR-X61): a manufacturer licence
    application belongs to the manufacturer module."""
    from apps.reports import datasets

    app = licence_app(admin, citizen, started=True)
    rows = datasets.rows_applications(admin, {"filters": {}, "period": {"period": "30d"}})
    row = next(r for r in rows if r["application_no"] == app.application_no)
    assert row["module"] == "manufacturer"


# ------------------------------------------------------------------ the buckets


def test_a_licence_application_in_progress_is_in_review(admin, citizen):
    """The licence chain's own words count as "in review" — the registration's words would have
    called it "not in review"."""
    app = licence_app(admin, citizen, started=True)
    assert app.state == S.UNDER_VERIFICATION  # the chain's own word for "with the officer"
    kpis = selectors.kpis(admin, f())
    assert kpis["applications"]["in_review"] >= 1


def test_an_issued_licence_application_is_approved(admin, citizen):
    """``ISSUED`` is the licence chain's end — the registration's approved states would have
    missed it."""
    app = licence_app(admin, citizen)
    app.state = S.ISSUED
    app.decided_at = timezone.now()
    app.save(update_fields=["state", "decided_at"])
    kpis = selectors.kpis(admin, f())
    assert kpis["applications"]["approved"] >= 1


def test_a_licence_application_does_not_count_as_approved_before_its_decision(admin, citizen):
    """An open licence application is in review and not approved — the two buckets do not
    overlap."""
    app = licence_app(admin, citizen, started=True)
    assert app.state != S.ISSUED
    kpis = selectors.kpis(admin, f())
    assert kpis["applications"]["approved"] == 0


# ------------------------------------------------------------------ the clock


def test_a_licence_applications_clock_is_the_open_tasks_deadline(admin, citizen):
    """The licence chain writes no ``Application.sla_due_on`` — its deadline is the open task's.

    The task is the chain's own (the policy's first step, opened by the engine), so the deadline
    is the one the chain really set.
    """
    app = licence_app(admin, citizen, started=True)
    task = open_task(app)
    assert app.sla_due_on is None
    q = selectors.open_applications_qs(admin, f())
    row = q.get(pk=app.pk)
    assert row.effective_due == task.due_on


def test_a_licence_application_past_its_deadline_is_a_clock_breach(admin, citizen):
    """The clock breach reads the effective deadline, so the licence chain's applications are
    counted too."""
    app = licence_app(admin, citizen, started=True)
    task = open_task(app)
    task.due_on = timezone.localdate() - timedelta(days=1)
    task.save(update_fields=["due_on"])
    breached = selectors.clock_breached_qs(admin, f())
    assert app.pk in {a.pk for a in breached}
    assert selectors.kpis(admin, f())["applications"]["sla_breached"] >= 1


def test_a_licence_application_inside_its_deadline_is_not_a_breach(admin, citizen):
    app = licence_app(admin, citizen, started=True)
    breached = selectors.clock_breached_qs(admin, f())
    assert app.pk not in {a.pk for a in breached}


def test_the_breach_drill_down_shows_the_licence_deadline(admin, citizen):
    """The row the drill-down shows carries the **effective** deadline — a blank would hide the
    breach from the officer."""
    app = licence_app(admin, citizen, started=True)
    task = open_task(app)
    due = timezone.localdate() - timedelta(days=2)
    task.due_on = due
    task.save(update_fields=["due_on"])
    objs = list(selectors.drilldown(admin, "sla_breached", f()))
    rows = selectors.rows("sla_breached", objs)
    row = next(r for r in rows if r["application_id"] == str(app.pk))
    assert row["sla_due_on"] == due


def test_a_registration_applications_own_deadline_wins(admin, citizen, fleet):
    """The registration's deadline is the whole application's clock — the task's is only the
    current stage's, so the application's own wins."""
    from apps.workflow.models import Application

    app = Application.objects.create(
        application_no="APP-R-CLOCK",
        type="NEW",
        state=S.UNDER_DSCC_VERIFICATION,
        op_zone=fleet.a,
        submitted_at=timezone.now(),
        sla_due_on=timezone.localdate() + timedelta(days=9),
        applicant_person=fleet.o1,
    )
    q = selectors.open_applications_qs(admin, f())
    row = q.get(pk=app.pk)
    assert row.effective_due == app.sla_due_on


def test_the_legal_decision_clock_wins_over_the_older_sla_date(admin, citizen, fleet):
    """X18: the breach report keeps the 30-working-day clock of Rule 4(3) (``legal_due_on``); the
    older ``sla_due_on`` (submit + 30) is only the fallback while that clock has not started."""
    from apps.workflow.models import Application

    today = timezone.localdate()
    started = Application.objects.create(
        application_no="APP-R-LEGAL",
        type="NEW",
        state=S.UNDER_DSCC_VERIFICATION,
        op_zone=fleet.a,
        submitted_at=timezone.now(),
        sla_due_on=today + timedelta(days=20),
        legal_due_on=today - timedelta(days=1),
        applicant_person=fleet.o1,
    )
    not_started = Application.objects.create(
        application_no="APP-R-NOCLOCK",
        type="NEW",
        state=S.UNDER_DSCC_VERIFICATION,
        op_zone=fleet.a,
        submitted_at=timezone.now(),
        sla_due_on=today - timedelta(days=2),
        applicant_person=fleet.o1,
    )
    q = selectors.open_applications_qs(admin, f())
    assert q.get(pk=started.pk).effective_due == started.legal_due_on
    assert q.get(pk=not_started.pk).effective_due == not_started.sla_due_on
    breached = set(selectors.clock_breached_qs(admin, f()).values_list("pk", flat=True))
    assert started.pk in breached and not_started.pk in breached
