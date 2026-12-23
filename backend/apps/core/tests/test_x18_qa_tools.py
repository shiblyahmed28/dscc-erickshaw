"""X18-T9: the QA-only tools (``seed_qa_load``, ``perf_smoke``) refuse to run anywhere but the QA
stack, build and remove their data set exactly, and print their tables. They were untested in T8,
which lowered the coverage; they write a lot of rows, so a mistake here would be expensive."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.finance.models import Invoice, Payee
from apps.fleet.models import Registration, Vehicle
from apps.fleet.tests.factories import make_zone
from apps.person.models import Person
from apps.workflow.models import Application

pytestmark = pytest.mark.django_db

SMALL = "0.002"  # 80 owners, 100 vehicles, 80 registrations, 160 applications, 400 invoices


@pytest.fixture
def qa_stack(monkeypatch, settings):
    monkeypatch.setenv("QA_STACK", "1")
    settings.DEBUG = True


@pytest.fixture
def base(db):
    make_zone("QL1")
    Payee.objects.create(code="QL", name_bn="ডিএসসিসি", name_en="DSCC")


def _run(*args):
    out = StringIO()
    call_command(*args, stdout=out)
    return out.getvalue()


def test_the_tools_refuse_outside_the_qa_stack(monkeypatch, settings):
    monkeypatch.delenv("QA_STACK", raising=False)
    settings.DEBUG = True
    for command in (("seed_qa_load",), ("perf_smoke", "endpoints")):
        with pytest.raises(CommandError, match="QA stack"):
            call_command(*command)
    monkeypatch.setenv("QA_STACK", "1")
    settings.DEBUG = False  # production-like: still refused
    with pytest.raises(CommandError, match="QA stack"):
        call_command("seed_qa_load")


def test_the_load_set_needs_a_zone_and_a_payee_first(qa_stack):
    with pytest.raises(CommandError, match="seed_demo"):
        call_command("seed_qa_load", "--scale", SMALL)


def test_the_load_set_is_built_marked_and_removed_exactly(qa_stack, base):
    before = (Person.objects.count(), Vehicle.objects.count(), Invoice.objects.count())
    text = _run("seed_qa_load", "--scale", SMALL)
    assert "load set: 80 owners, 100 vehicles, 80 registrations, 160 applications, 400" in text
    assert Person.objects.count() == before[0] + 80
    assert Vehicle.objects.filter(chassis_no__startswith="LOAD").count() == 100
    assert Registration.objects.count() >= 80
    assert Application.objects.count() >= 160
    assert Invoice.objects.count() == before[2] + 400
    # a second run is refused until the first set is removed
    with pytest.raises(CommandError, match="--remove"):
        call_command("seed_qa_load", "--scale", SMALL)
    call_command("seed_qa_load", "--remove")
    assert (Person.objects.count(), Vehicle.objects.count(), Invoice.objects.count()) == before
    assert Application.objects.count() == 0 and Registration.objects.count() == 0


def test_the_endpoint_table_lists_every_path_with_its_status(qa_stack, base, django_user_model):
    django_user_model.objects.create_superuser("perf@dscc.local", "pw-12345-test")
    call_command("seed_qa_load", "--scale", SMALL, stdout=StringIO())
    text = _run("perf_smoke", "endpoints", "--runs", "1")
    rows = [line for line in text.splitlines() if line.startswith("| `/api/")]
    assert len(rows) >= 20
    assert all(
        line.rstrip().endswith("|") and line.split("|")[-2].strip().isdigit() for line in rows
    )
    assert "| officer |" in text and "| citizen |" in text


def test_the_endpoint_table_asks_for_the_load_set_first(qa_stack, django_user_model):
    django_user_model.objects.create_superuser("perf@dscc.local", "pw-12345-test")
    with pytest.raises(CommandError, match="seed_qa_load"):
        call_command("perf_smoke", "endpoints")


@pytest.mark.django_db(transaction=True)
def test_the_load_run_counts_requests_and_errors(qa_stack, base, django_user_model):
    django_user_model.objects.create_superuser("perf@dscc.local", "pw-12345-test")
    call_command("seed_qa_load", "--scale", SMALL, stdout=StringIO())
    text = _run("perf_smoke", "load", "--users", "2", "--seconds", "2")
    assert "2 users for 2 s" in text
    assert "| officer queue |" in text and "| citizen home |" in text
