# ruff: noqa: F811
"""X10.5: the data intents — a citizen's own next steps, status, dues, cases, expiry and office; an
officer's vehicle lookup, tasks and today's counts. Each one shows only what the page would."""

import pytest

from apps.assistant import engine
from apps.assistant.intents_officer import looks_like_vehicle_number, vehicle_term
from apps.citizen.tests.test_clarification import chain, submitted_online  # noqa: F401
from apps.core import settings_store
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_registration_api import issued  # noqa: F401

from .conftest import api  # noqa: F401

pytestmark = pytest.mark.django_db


def ask(message, user, lang=None):
    return engine.engine_for(user).answer(message, user, lang, None)


# ------------------------------------------------------------------------------ citizen


def test_the_next_steps_are_the_citizens_real_ones_with_a_button(make_citizen, world):
    citizen, app_id = submitted_online(make_citizen, world)
    from apps.workflow.models import Application

    number = Application.objects.get(pk=app_id).application_no

    en = ask("what should I do next", citizen)
    assert en.intent == "task:citizen.next_steps"
    assert number in en.text and "Pay the fee" in en.text
    assert (
        en.links
        and en.links[0]["path"].startswith("/dues/")
        and en.links[0]["path"].endswith("/pay")
    )

    bn = ask("আমার পরবর্তী করণীয় কী?", citizen)
    assert bn.intent == "task:citizen.next_steps" and number in bn.text
    assert "ফি পরিশোধ করুন" in bn.text and bn.links


def test_a_citizen_with_nothing_waiting_is_told_so_and_pointed_to_the_list(make_citizen):
    reply = ask("what should I do next", make_citizen())
    assert reply.intent == "task:citizen.next_steps" and "Nothing is waiting" in reply.text
    assert reply.links[0]["path"] == "/applications"


def test_the_status_of_an_own_application_by_its_number_also_in_bangla_digits(make_citizen, world):
    citizen, app_id = submitted_online(make_citizen, world)
    from apps.workflow.models import Application

    number = Application.objects.get(pk=app_id).application_no
    bn_number = number.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))

    for message in (f"status of {number}", f"আমার আবেদন {bn_number} এর অবস্থা কী"):
        reply = ask(message, citizen)
        assert reply.intent == "task:citizen.status", message
        assert number in reply.text and reply.links


def test_someone_elses_application_and_a_made_up_number_get_the_same_neutral_answer(
    make_citizen, world
):
    """Hard rule 19: the refusal never says whether the application exists."""
    _owner, app_id = submitted_online(make_citizen, world)
    from apps.workflow.models import Application

    number = Application.objects.get(pk=app_id).application_no
    stranger = make_citizen()
    other = ask(f"status of {number}", stranger)
    invented = ask("status of APP-2026-999999", stranger)
    assert other.text == invented.text
    assert number not in other.text and other.links == invented.links


def test_a_status_question_without_a_number_asks_for_it(make_citizen):
    reply = ask("what is the status of my application", make_citizen())
    assert reply.intent == "task:citizen.status" and "number" in reply.text.lower()


def test_dues_are_the_citizens_own_open_invoices(make_citizen, world):
    citizen, _ = submitted_online(make_citizen, world)
    reply = ask("what do I owe", citizen)
    assert reply.intent == "task:citizen.dues" and "unpaid invoice" in reply.text
    assert reply.links[0]["path"] == "/dues"
    assert "owe nothing" in ask("what do I owe", make_citizen()).text
    assert "বকেয়া নেই" in ask("আমার কত বকেয়া আছে", make_citizen()).text


def test_cases_lists_only_the_citizens_own(make_citizen):
    reply = ask("show my cases", make_citizen())
    assert reply.intent == "task:citizen.cases" and "no case" in reply.text
    assert reply.links[0]["path"] == "/cases"


def test_expiry_lists_the_registration_and_certificate_dates_earliest_first(
    make_citizen, issued, django_user_model
):
    reg = issued["reg"]
    owner = reg.owner_person
    user = make_citizen()
    user.person = owner
    user.save()
    reply = ask("when does my registration expire", user)
    assert reply.intent == "task:citizen.expiry"
    assert reg.plate_no_en in reply.text and "days left" in reply.text
    assert f"Fitness certificate, chassis {reg.vehicle.chassis_no}" in reply.text  # B-135
    assert "no current registration" in ask("when does my registration expire", make_citizen()).text


def test_the_office_answer_is_the_head_office_and_the_hotline(make_citizen):
    user = make_citizen()
    settings_store.save_current("CITY_HOTLINE", "16999", group="city")
    reply = ask("where is the nearest office", user)
    assert reply.intent == "task:citizen.office"
    assert "Head office" in reply.text and "Hotline: 16999" in reply.text
    settings_store.save_current("CITY_HOTLINE", "", group="city")  # X11 I-65: optional
    reply = ask("where is the nearest office", user)
    assert "Head office" in reply.text and "Hotline" not in reply.text


# ------------------------------------------------------------------------------ officer


def test_the_core_of_a_plate_is_its_letter_and_its_digit_groups():
    from apps.assistant.intents_officer import plate_core

    assert plate_core("দক্ষিণ-গ-01-00001") == "গ 01 00001"
    assert plate_core("dscc-er-2026-000001") == "er 2026 000001"


def test_an_officer_finds_a_vehicle_by_its_plate_in_bangla_digits(issued, person):
    reg, officer = issued["reg"], person("officer")
    assert reg.plate_no_bn == "ঢাকা দক্ষিণ-গ-০১-০০০০১"

    for message in (
        "ঢাকা দক্ষিণ-গ-০১-০০০০১",
        "নিবন্ধন নম্বর দিয়ে গাড়ি খুঁজুন ঢাকা দক্ষিণ-গ-০১-০০০০১",
        f"find vehicle {reg.plate_no_en}",
        f"vehicle {reg.registration_no}",
        "গ-০১-০০০০১",
    ):
        reply = ask(message, officer)
        assert reply.intent == "task:officer.find_vehicle", message
        assert "1 vehicle found" in reply.text or "১টি গাড়ি পাওয়া গেছে" in reply.text, (
            message,
            reply.text,
        )
        assert reply.links[0]["path"] == f"/vehicles/{reg.vehicle_id}", message


def test_the_lookup_obeys_the_officers_zone_and_permission(issued, person):
    from apps.fleet.tests.factories import make_zone

    reg = issued["reg"]
    elsewhere = person("officer", zone=make_zone("Z7", "ঘ", "GHA"))
    reply = ask("ঢাকা দক্ষিণ-গ-০১-০০০০১", elsewhere, "en")
    assert reply.intent == "task:officer.find_vehicle" and reply.links == []
    assert str(reg.vehicle_id) not in reply.text and "no vehicle" in reply.text

    nobody = person("data_entry_operator")
    from apps.iam.models import UserRole

    UserRole.objects.filter(user=nobody).delete()
    from apps.iam import access

    access.bump_user_version(nobody.pk)
    reply = ask("find vehicle ঢাকা দক্ষিণ-গ-০১-০০০০১", nobody, "en")
    assert reply.text == "You do not have permission to see this information."


def test_asking_for_a_vehicle_without_a_number_asks_for_it(person):
    reply = ask("find a vehicle by registration number", person("officer"))
    assert (
        reply.intent == "task:officer.find_vehicle" and "Type the registration number" in reply.text
    )


def test_the_term_of_a_lookup_drops_the_command_words_and_keeps_the_number():
    assert (
        vehicle_term("নিবন্ধন নম্বর দিয়ে গাড়ি খুঁজুন ঢাকা দক্ষিণ-গ-০১-০০০০১") == "দক্ষিণ-গ-01-00001"
    )  # the city word is a stop word
    assert vehicle_term("find vehicle GA-01-00001") == "ga-01-00001"
    assert looks_like_vehicle_number("GA-01-00001") and not looks_like_vehicle_number(
        "how to file a case"
    )
    assert not looks_like_vehicle_number("find a vehicle")


def test_open_task_counts_need_the_approval_right(person):
    officer = person("officer")
    reply = ask("how many open tasks do I have", officer)
    assert reply.intent == "task:officer.tasks" and "open task" in reply.text
    assert reply.links[0]["path"] == "/approvals"
    nobody = person("auditor")
    assert "no approval tasks" in ask("how many open tasks do I have", nobody).text


def test_todays_counts_need_the_dashboard_right_and_use_the_dashboards_numbers(person, issued):
    reply = ask("today's counts", person("officer"))
    assert reply.intent == "task:officer.today" and "submitted" in reply.text
    from apps.iam.models import UserRole

    quiet = person("data_entry_operator")
    UserRole.objects.filter(user=quiet).delete()
    from apps.iam import access

    access.bump_user_version(quiet.pk)
    assert "may not open the dashboard" in ask("today's counts", quiet).text


def test_a_citizen_cannot_reach_an_officer_intent(make_citizen):
    reply = ask("how many open tasks do I have", make_citizen())
    assert reply.intent != "task:officer.tasks"
    reply = ask("find vehicle GA-01-00001", make_citizen())
    assert reply.intent != "task:officer.find_vehicle"
