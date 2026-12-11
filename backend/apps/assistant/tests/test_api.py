"""X10.5, X14: ``POST /assistant/citizen/message/``, ``POST /assistant/officer/message/`` and
``GET /assistant/unanswered/``."""

import pytest

from apps.assistant.models import AssistantLog
from apps.core import settings_store

from .conftest import api

pytestmark = pytest.mark.django_db
URL = "/api/v1/assistant/citizen/message/"
OFFICER_URL = "/api/v1/assistant/officer/message/"
REPORT = "/api/v1/assistant/unanswered/"


def test_a_visitor_gets_the_public_answers_and_a_signin_hint_for_data(make_citizen):
    r = api().post(URL, {"message": "how much is the registration fee"}, format="json")
    assert r.status_code == 200, r.content
    body = r.json()
    assert body["intent"] == "bank:fee.reg" and body["lang"] == "en"
    assert set(body) == {"text", "quick_replies", "links", "intent", "confidence", "lang"}

    hint = api().post(URL, {"message": "what should I do next"}, format="json").json()
    assert hint["intent"] == "signin"


def test_a_citizen_is_answered_from_their_own_records(make_citizen):
    r = api(make_citizen()).post(
        URL, {"message": "আমার পরবর্তী করণীয় কী", "lang": "bn"}, format="json"
    )
    assert r.status_code == 200
    assert r.json()["intent"] == "task:citizen.next_steps"


def test_a_staff_user_needs_the_assistant_right(person, django_user_model):
    body = {"message": "today's counts"}
    assert api(person("officer")).post(OFFICER_URL, body, format="json").status_code == 200
    from apps.iam.models import UserRole

    quiet = person("data_entry_operator")  # this role does not hold assistant.use
    assert api(quiet).post(OFFICER_URL, body, format="json").status_code == 403
    UserRole.objects.filter(user=quiet).delete()


def test_each_endpoint_refuses_the_other_kind_of_user(person, make_citizen):
    body = {"message": "hello"}
    assert api().post(OFFICER_URL, body, format="json").status_code == 401
    assert api(make_citizen()).post(OFFICER_URL, body, format="json").status_code == 403
    assert api(person("officer")).post(URL, body, format="json").status_code == 403
    # the old shared endpoint is gone
    assert api().post("/api/v1/assistant/message/", body, format="json").status_code == 404


def test_a_bad_body_is_refused(make_citizen):
    assert api().post(URL, {}, format="json").status_code == 400
    assert api().post(URL, {"message": "x" * 301}, format="json").status_code == 400
    assert api().post(URL, {"message": "hi", "lang": "fr"}, format="json").status_code == 400


def test_the_message_is_not_kept_unless_it_was_not_understood_and_holds_no_personal_data(
    make_citizen,
):
    client = api(make_citizen())
    client.post(URL, {"message": "my nid is 1990123456789 how do I register"}, format="json")
    client.post(URL, {"message": "call me on 01712345678 zzz qqq"}, format="json")
    client.post(URL, {"message": "qqq www eee"}, format="json")
    rows = {r.text for r in AssistantLog.objects.all()}
    assert rows == {"", "qqq www eee"}
    assert not AssistantLog.objects.filter(text__contains="1990").exists()
    assert not AssistantLog.objects.filter(text__contains="0171").exists()


def test_the_rate_is_a_setting_per_user_and_per_address_for_a_visitor(make_citizen):
    settings_store.save_current("ASSISTANT_RATE", "3/min", group="system")
    one, two = make_citizen(), make_citizen()
    for _ in range(3):
        assert api(one).post(URL, {"message": "hello"}, format="json").status_code == 200
    assert api(one).post(URL, {"message": "hello"}, format="json").status_code == 429
    assert api(two).post(URL, {"message": "hello"}, format="json").status_code == 200  # own count

    visitor = api()
    for _ in range(3):
        assert visitor.post(URL, {"message": "hello"}, format="json").status_code == 200
    assert visitor.post(URL, {"message": "hello"}, format="json").status_code == 429


def test_the_default_rate_is_thirty_a_minute(make_citizen):
    from apps.assistant.throttles import DEFAULT_RATE

    assert DEFAULT_RATE == "30/min"
    assert settings_store.get_value("ASSISTANT_RATE") == "30/min"


def test_the_report_of_unanswered_questions_needs_assistant_view_log(person, grant, make_citizen):
    api(make_citizen()).post(URL, {"message": "zzz qqq"}, format="json")
    api().post(URL, {"message": "zzz qqq"}, format="json")
    api().post(URL, {"message": "how much is the form"}, format="json")

    assert api().get(REPORT).status_code in (401, 403)
    assert api(make_citizen()).get(REPORT).status_code == 403
    officer = person("officer")
    assert api(officer).get(REPORT).status_code == 403  # a normal officer does not read the log

    grant(officer, "assistant.view_log")
    body = api(officer).get(REPORT).json()
    assert body["total"] == 3 and body["unanswered"] == 2
    assert body["answered_percent"] == 33.3
    assert body["questions"] == [{"text": "zzz qqq", "lang": "en", "count": 2}]
    assert body["by_intent"]["fallback"] == 2


def test_the_log_is_append_only_in_the_admin(admin_client=None):
    from django.contrib import admin

    from apps.assistant.admin import AssistantLogAdmin

    model_admin = AssistantLogAdmin(AssistantLog, admin.site)
    assert not model_admin.has_add_permission(None)
    assert not model_admin.has_change_permission(None)
    assert not model_admin.has_delete_permission(None)
