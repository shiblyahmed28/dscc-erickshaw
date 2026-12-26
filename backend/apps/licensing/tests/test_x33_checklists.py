"""X3.3: scoring and pass rules, settings-based limits, template versions, runs and the PDF."""

import re
from decimal import Decimal
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.licensing import checklist_documents, checklists, scoring
from apps.licensing.enums import ChecklistKind
from apps.licensing.models import ChecklistRun, ChecklistTemplate
from apps.workflow.enums import ApplicationType

from .test_x33_appointments import make_app

pytestmark = pytest.mark.django_db
D = Decimal


@pytest.fixture
def boss(django_user_model):
    return django_user_model.objects.create_user(
        "boss.c@dscc.local", "pw-12345-test", user_type="STAFF"
    )


@pytest.fixture
def seeded(boss):
    call_command("seed_checklist_templates", verbosity=0)


def picture(actor: Any, n: int = 1, mime: str = "image/png", purpose: str = "CHECKLIST_PHOTO"):
    return File.objects.create(
        object_key=f"x33/{n}.png",
        original_name=f"{n}.png",
        mime_type=mime,
        size_bytes=10,
        sha256=f"{n:064d}",
        purpose=purpose,
        uploaded_by=actor,
    )


def answers_for(run: ChecklistRun, actor: Any, **override: Any) -> list[dict[str, Any]]:
    """Passing answers for every item of the run's template (with photos where required)."""
    out: list[dict[str, Any]] = []
    for key, item in checklists.items_of(run.template).items():
        entry: dict[str, Any] = {"item": key}
        if item.item_type == "YES_NO":
            entry["yes"] = True
        elif item.item_type == "SCORE":
            entry["number"] = str(item.max_score)
        elif item.item_type == "NUMBER":
            low, high = checklists.limits_of(item, timezone.localdate())
            if item.target_value is not None:
                entry["number"] = str(item.target_value)
            else:
                entry["number"] = str(low if low is not None else high)
        else:
            entry["text"] = "ঠিক আছে"
        if item.photo_required:
            entry["photo"] = picture(actor, n=len(out) + 100).pk
        entry.update(override.get(key, {}))
        out.append(entry)
    return out


def run_of(boss: Any, kind: str, type_: ApplicationType = ApplicationType.GARAGE_LICENCE):
    return checklists.start_run(actor=boss, application=make_app(boss, type_), kind=kind)


# ------------------------------------------------------------------ pure scoring


def item(key: str, kind: str, **kw: Any) -> scoring.Item:
    return scoring.Item(key=key, item_type=kind, **kw)


def test_points_percent_and_pass_marks():
    sections = (
        scoring.Section("written", (item("m", "SCORE", max_score=D(100), number=D(61)),), D(60)),
        scoring.Section("oral", (item("m", "SCORE", max_score=D(100), number=D(59)),), D(60)),
    )
    result = scoring.score(sections)
    assert [s.passed for s in result.sections] == [True, False]
    assert result.passed is False and result.percent == D("60.00")  # every part must reach it
    assert scoring.score(sections[:1]).passed is True
    assert scoring.score(sections[:1], overall_mark=D(70)).passed is False


def test_a_mandatory_failure_fails_however_high_the_score():
    section = scoring.Section(
        "s",
        (
            item("a", "SCORE", max_score=D(100), number=D(100)),
            item("brakes", "YES_NO", yes=False),
            item("solar", "YES_NO", yes=False, mandatory=False),
        ),
    )
    result = scoring.score((section,))
    assert result.passed is False and result.sections[0].failed_items == ["brakes"]
    assert result.items[("s", "solar")].passed is False  # recorded, but not fatal


def test_weights_numbers_and_text():
    section = scoring.Section(
        "s",
        (
            item("horn", "NUMBER", weight=D(2), high=D(40), number=D(40)),  # on the limit: in
            item("speed", "NUMBER", high=D(25), number=D("25.01"), mandatory=False),
            item("note", "TEXT", text="x"),
        ),
    )
    result = scoring.score((section,))
    assert (result.points, result.max_points) == (D(2), D(3))
    assert result.percent == D("66.67") and result.passed is True
    empty = scoring.score((scoring.Section("t", (item("n", "TEXT"),), D(60)),))
    assert empty.percent == D(100) and empty.passed is True


# ------------------------------------------------------------------ seeds and templates


def test_the_seed_makes_one_template_per_kind_once(seeded):
    assert {t.kind for t in ChecklistTemplate.objects.all()} == set(ChecklistKind.values)
    call_command("seed_checklist_templates", verbosity=0)
    assert ChecklistTemplate.objects.count() == len(ChecklistKind.values)
    exam = checklists.current_template("DL_EXAM")
    assert exam is not None
    assert [s.code for s in exam.sections.all()] == ["written", "oral", "practical"]
    assert {s.pass_setting for s in exam.sections.all()} == {"DL_EXAM_PASS_PERCENT"}


GOOD_SECTIONS = [
    {
        "code": "s",
        "name_bn": "অংশ",
        "name_en": "Part",
        "items": [{"code": "i", "name_bn": "প্রশ্ন", "name_en": "Q", "item_type": "YES_NO"}],
    }
]


def publish(boss: Any, sections: list[dict[str, Any]] = GOOD_SECTIONS, **kw: Any):
    values = {"kind": "GARAGE_SITE", "name_bn": "ক", "name_en": "A", "sections": sections, **kw}
    return checklists.publish_template(actor=boss, **values)


def with_item(**fields: Any) -> list[dict[str, Any]]:
    base = {"code": "i", "name_bn": "প্রশ্ন", "name_en": "Q", "item_type": "NUMBER"}
    return [{**GOOD_SECTIONS[0], "items": [{**base, **fields}]}]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"sections": []},
        {"sections": [{**GOOD_SECTIONS[0], "items": []}]},
        {"sections": GOOD_SECTIONS * 2},  # two sections share a code
        {"sections": with_item()},  # a number with no limit
        {"sections": with_item(target_value=15)},  # a target without a tolerance
        {"sections": with_item(max_setting="CITY_NAME_EN")},  # not a number setting
        {"sections": with_item(max_setting="NO_SUCH_SETTING")},
        {"sections": with_item(min_value=5, max_value=1)},
        {"sections": with_item(item_type="SCORE")},  # no highest score
        {"sections": with_item(item_type="PHONE")},
        {"pass_percent": 101},
        {"name_en": " "},
    ],
)
def test_a_bad_template_is_refused(boss, kwargs):
    with pytest.raises(BusinessRuleError) as exc:
        publish(boss, **kwargs)
    assert exc.value.code == "CHECKLIST_TEMPLATE_INVALID"
    assert not ChecklistTemplate.objects.exists()


def test_a_new_version_leaves_old_runs_on_their_version(boss):
    first = publish(boss)
    run = checklists.start_run(actor=boss, application=make_app(boss), kind="GARAGE_SITE")
    second = publish(boss, sections=with_item(max_value=5))
    first.refresh_from_db()
    run.refresh_from_db()
    assert (first.version, second.version) == (1, 2)
    assert (first.is_current, second.is_current) == (False, True)
    assert run.template == first
    assert list(checklists.items_of(run.template)) == ["s.i"]
    checklists.save_answers(actor=boss, run=run, answers=[{"item": "s.i", "yes": True}])
    assert checklists.sign(actor=boss, run=run).result == "PASS"  # the old yes/no question
    other = checklists.start_run(actor=boss, application=make_app(boss), kind="GARAGE_SITE")
    assert other.template == second


# ------------------------------------------------------------------ runs


def test_a_run_computes_totals_and_pass_and_prints(boss, seeded):
    from apps.core import pdf

    run = run_of(boss, "GARAGE_SITE")
    checklists.save_answers(actor=boss, run=run, answers=answers_for(run, boss))
    signed = checklists.sign(actor=boss, run=run)
    assert signed.status == "SIGNED" and signed.result == "PASS"
    assert signed.max_points is not None and signed.max_points > 0
    assert signed.percent == D("100.00") and signed.total_points == signed.max_points
    assert [s["code"] for s in signed.summary["sections"]] == ["premises", "utilities"]
    context = checklist_documents.context(signed)
    assert context["result_en"] == "PASS" and context["application_no"]
    # a Bangla paper shows Bangla digits (B-136)
    assert context["percent"] == "১০০" and not re.search(
        r"[0-9]", context["sections"][0]["percent"]
    )
    body = pdf.render_bytes(checklist_documents.TEMPLATE, context)
    assert body.startswith(b"%PDF") and len(body) > 10_000


def test_signing_makes_the_pdf_after_commit(
    boss, seeded, django_capture_on_commit_callbacks, monkeypatch
):
    made: list[str] = []
    monkeypatch.setattr(
        "apps.licensing.tasks.make_checklist_pdf.delay", lambda pk: made.append(str(pk))
    )
    run = run_of(boss, "GARAGE_SITE")
    checklists.save_answers(actor=boss, run=run, answers=answers_for(run, boss))
    with django_capture_on_commit_callbacks(execute=True):
        checklists.sign(actor=boss, run=run)
    assert made == [str(run.pk)]


def test_missing_mandatory_answers_and_photos_stop_the_signature(boss, seeded):
    run = run_of(boss, "GARAGE_SITE")
    entries = [e for e in answers_for(run, boss) if e["item"] not in ("premises.address_matches",)]
    for entry in entries:
        entry.pop("photo", None)
    checklists.save_answers(actor=boss, run=run, answers=entries)
    assert checklists.missing_items(run) == ["premises.address_matches", "premises.site_photo"]
    with pytest.raises(BusinessRuleError) as exc:
        checklists.sign(actor=boss, run=run)
    assert exc.value.code == "CHECKLIST_INCOMPLETE"
    run.refresh_from_db()
    assert run.status == "DRAFT" and run.result == ""


def test_a_signed_run_is_frozen(boss, seeded):
    run = run_of(boss, "GARAGE_SITE")
    checklists.save_answers(actor=boss, run=run, answers=answers_for(run, boss))
    checklists.sign(actor=boss, run=run)
    for call in (
        lambda: checklists.save_answers(actor=boss, run=run, answers=[]),
        lambda: checklists.sign(actor=boss, run=run),
    ):
        with pytest.raises(BusinessRuleError) as exc:
            call()
        assert exc.value.code == "CHECKLIST_SIGNED"


def test_limits_come_from_the_settings_and_are_kept_with_the_result(boss, seeded):
    run = run_of(boss, "MODEL_TEST", ApplicationType.MANUFACTURER_LICENCE)
    horn = {"safety.horn": {"number": "42"}}
    checklists.save_answers(actor=boss, run=run, answers=answers_for(run, boss, **horn))
    # 42 dB is over the default CHASSIS_MAX_HORN_DB (40)
    failed, _limits = checklists.evaluate(run, timezone.localdate())
    assert failed.passed is False
    setting.change_setting(actor=boss, key="CHASSIS_MAX_HORN_DB", value="45")
    signed = checklists.sign(actor=boss, run=run)
    assert signed.result == "PASS"
    answer = signed.answers.get(item__code="horn")
    assert answer.limit_max == D(45) and answer.passed is True
    setting.change_setting(actor=boss, key="CHASSIS_MAX_HORN_DB", value="35")
    signed.refresh_from_db()
    assert signed.result == "PASS"  # a later change never rewrites a signed result
    assert checklist_documents.context(signed)["sections"][0]["items"][2]["limit"] == "≤ ৪৫"


@pytest.mark.parametrize(
    ("reading", "result"), [("13.5", "PASS"), ("16.5", "PASS"), ("13.4", "FAIL"), ("16.6", "FAIL")]
)
def test_the_speedometer_tolerance_is_a_setting(boss, seeded, reading, result):
    run = run_of(boss, "MODEL_TEST", ApplicationType.MANUFACTURER_LICENCE)
    entries = answers_for(run, boss, **{"speedometer.reading_15": {"number": reading}})
    checklists.save_answers(actor=boss, run=run, answers=entries)
    assert checklists.sign(actor=boss, run=run).result == result  # 15 ± 10 %


@pytest.mark.parametrize(("oral", "result"), [("60", "PASS"), ("59", "FAIL")])
def test_every_part_of_the_driving_exam_reaches_the_pass_mark(boss, seeded, oral, result):
    run = run_of(boss, "DL_EXAM", ApplicationType.DRIVING_LICENCE)
    entries = answers_for(run, boss, **{"oral.marks": {"number": oral}})
    checklists.save_answers(actor=boss, run=run, answers=entries)
    signed = checklists.sign(actor=boss, run=run)
    assert signed.result == result
    assert signed.summary["sections"][1]["pass_mark"] == "60"


def test_the_pass_mark_setting_moves_the_exam(boss, seeded):
    setting.change_setting(actor=boss, key="DL_EXAM_PASS_PERCENT", value=80)
    run = run_of(boss, "DL_EXAM", ApplicationType.DRIVING_LICENCE)
    entries = answers_for(run, boss, **{"oral.marks": {"number": "70"}})
    checklists.save_answers(actor=boss, run=run, answers=entries)
    assert checklists.sign(actor=boss, run=run).result == "FAIL"


# ------------------------------------------------------------------ rules of a run


def test_which_checklists_an_application_takes_and_one_draft(boss, seeded):
    app = make_app(boss, ApplicationType.DRIVING_LICENCE)
    with pytest.raises(BusinessRuleError) as wrong:
        checklists.start_run(actor=boss, application=app, kind="GARAGE_SITE")
    assert wrong.value.code == "CHECKLIST_KIND_INVALID"
    checklists.start_run(actor=boss, application=app, kind="DL_EXAM")
    with pytest.raises(BusinessRuleError) as twice:
        checklists.start_run(actor=boss, application=app, kind="DL_EXAM")
    assert twice.value.code == "CHECKLIST_DRAFT_EXISTS"
    with pytest.raises(BusinessRuleError) as closed:
        checklists.start_run(
            actor=boss, application=make_app(boss, state="FORM_OPEN"), kind="GARAGE_SITE"
        )
    assert closed.value.code == "APPOINTMENT_APPLICATION_NOT_OPEN"


@pytest.mark.parametrize(
    "entry",
    [
        {"item": "premises.nothing", "yes": True},
        {"item": "premises.address_matches", "yes": "yes"},
        {"item": "premises.capacity", "number": "many"},
        {"item": "premises.capacity", "number": "999999999999"},
    ],
)
def test_bad_answers_are_refused(boss, seeded, entry):
    run = run_of(boss, "GARAGE_SITE")
    with pytest.raises(BusinessRuleError) as exc:
        checklists.save_answers(actor=boss, run=run, answers=[entry])
    assert exc.value.code in ("CHECKLIST_ITEM_UNKNOWN", "CHECKLIST_VALUE_INVALID")


def test_a_score_stays_within_its_highest(boss, seeded):
    run = run_of(boss, "DL_EXAM", ApplicationType.DRIVING_LICENCE)
    for number in ("101", "-1"):
        with pytest.raises(BusinessRuleError) as exc:
            checklists.save_answers(
                actor=boss, run=run, answers=[{"item": "oral.marks", "number": number}]
            )
        assert exc.value.code == "CHECKLIST_VALUE_INVALID"


def test_only_your_own_checklist_picture(boss, seeded, django_user_model):
    other = django_user_model.objects.create_user("o@dscc.local", "pw", user_type="STAFF")
    run = run_of(boss, "GARAGE_SITE")
    for file in (
        picture(other, 1),  # someone else's upload
        picture(boss, 2, mime="application/pdf"),
        picture(boss, 3, purpose="APPLICATION_DOC"),
    ):
        with pytest.raises(BusinessRuleError) as exc:
            checklists.save_answers(
                actor=boss, run=run, answers=[{"item": "premises.site_photo", "photo": file.pk}]
            )
        assert exc.value.code == "CHECKLIST_PHOTO_INVALID"
    mine = picture(boss, 4)
    checklists.save_answers(
        actor=boss, run=run, answers=[{"item": "premises.site_photo", "photo": mine.pk}]
    )
    # a colleague saving the same answer again keeps the picture that is already on it
    checklists.save_answers(
        actor=other, run=run, answers=[{"item": "premises.site_photo", "photo": mine.pk}]
    )


# ------------------------------------------------------------------ review fixes (X3.3 ★)


@pytest.mark.parametrize("code", ["a.b", "A", "two words", "x" * 41, "ক"])
def test_a_section_or_item_code_is_a_plain_identifier(boss, code):
    item_fields = {"code": code, "name_bn": "প", "name_en": "Q", "item_type": "YES_NO"}
    for sections in (
        [{**GOOD_SECTIONS[0], "code": code}],
        [{**GOOD_SECTIONS[0], "items": [item_fields]}],
    ):
        with pytest.raises(BusinessRuleError) as exc:
            publish(boss, sections=sections)
        assert exc.value.code == "CHECKLIST_TEMPLATE_INVALID"


@pytest.mark.parametrize(
    "sections",
    [["text"], [{**GOOD_SECTIONS[0], "items": "text"}], with_item(max_value="1e30")],
)
def test_a_malformed_template_is_a_refusal_not_a_server_error(boss, sections):
    with pytest.raises(BusinessRuleError) as exc:
        publish(boss, sections=sections)
    assert exc.value.code == "CHECKLIST_TEMPLATE_INVALID"


def test_the_refusals_name_the_item_in_the_readers_language(boss, seeded):
    run = run_of(boss, "GARAGE_SITE")
    with pytest.raises(BusinessRuleError) as value:
        checklists.save_answers(
            actor=boss, run=run, answers=[{"item": "premises.capacity", "number": "x"}]
        )
    assert "রাখা যায়" in value.value.message_bn and "hold" in value.value.message_en
    with pytest.raises(BusinessRuleError) as missing:
        checklists.sign(actor=boss, run=run)
    assert "premises." not in missing.value.message_bn + missing.value.message_en


def test_answers_publishing_and_signing_are_audited(boss, seeded):
    from apps.core.models import AuditLog

    run = run_of(boss, "GARAGE_SITE")
    checklists.save_answers(actor=boss, run=run, answers=answers_for(run, boss))
    checklists.sign(actor=boss, run=run)
    rows = AuditLog.objects.filter(entity="licensing.checklist_run", entity_id=str(run.pk))
    actions = [r.action for r in rows.order_by("id")]
    assert actions[:3] == ["CREATE", "UPDATE", "SUBMIT"]
    saved = rows.get(action="UPDATE", after__has_key="answers")
    assert (saved.after or {})["answers"]["premises.address_matches"]["yes"] is True
    assert AuditLog.objects.filter(entity="licensing.checklist_template").count() == 5


def test_a_run_never_hangs_on_a_cancelled_appointment(boss, seeded):
    from apps.licensing import appointments

    app = make_app(boss)
    appt = appointments.schedule(
        actor=boss, application=app, purpose="SITE_VISIT", day=timezone.localdate()
    )
    appointments.cancel(actor=boss, appointment=appt, reason="moved elsewhere")
    appt.refresh_from_db()
    with pytest.raises(BusinessRuleError) as exc:
        checklists.start_run(actor=boss, application=app, kind="GARAGE_SITE", appointment=appt)
    assert exc.value.code == "CHECKLIST_KIND_INVALID"


# ------------------------------------------------------------------ independent review


@pytest.mark.parametrize("reading", ["1e1000000", "-1e1000000", "99999999.999"])
def test_an_extreme_reading_is_a_refusal_not_a_server_error(boss, seeded, reading):
    run = run_of(boss, "GARAGE_SITE")
    with pytest.raises(BusinessRuleError) as err:
        checklists.save_answers(
            actor=boss, run=run, answers=[{"item": "premises.capacity", "number": reading}]
        )
    assert err.value.code == "CHECKLIST_VALUE_INVALID"
    section = run.template.sections.get(code="premises")
    assert section.name_en in err.value.message_en


@pytest.mark.parametrize("weight", ["0.004", "1e1000000"])
def test_a_weight_that_would_be_stored_as_nothing_or_overflows_is_refused(boss, weight):
    with pytest.raises(BusinessRuleError) as err:
        publish(boss, with_item(weight=weight, max_value=5))
    assert err.value.code == "CHECKLIST_TEMPLATE_INVALID"


def test_a_changed_remark_is_audited(boss, seeded):
    from apps.core.models import AuditLog

    run = run_of(boss, "GARAGE_SITE")
    checklists.save_answers(
        actor=boss,
        run=run,
        answers=[{"item": "premises.address_matches", "yes": True, "remarks": "গেট ভাঙা"}],
    )
    row = AuditLog.objects.filter(entity="licensing.checklist_run", entity_id=str(run.pk)).latest(
        "at"
    )
    assert row.after is not None
    assert row.after["answers"]["premises.address_matches"]["remarks"] == "গেট ভাঙা"


# ------------------------------------------------------------------ audit Phase X3


@pytest.mark.parametrize(
    "kwargs",
    [
        {"sections": with_item(max_value=35, max_setting="CHASSIS_MAX_HORN_DB")},
        {"sections": with_item(min_value=5, min_setting="CHASSIS_MAX_HORN_DB")},
        {"sections": with_item(target_value=15, tolerance_setting="DL_EXAM_PASS_PERCENT",
                               max_value=20)},
        {"sections": [{**GOOD_SECTIONS[0], "pass_percent": 80,
                       "pass_setting": "DL_EXAM_PASS_PERCENT"}]},
        {"pass_percent": 80, "pass_setting": "DL_EXAM_PASS_PERCENT"},
    ],
)  # fmt: skip
def test_a_typed_number_beside_a_setting_is_refused_not_ignored(boss, kwargs):
    with pytest.raises(BusinessRuleError) as exc:
        publish(boss, **kwargs)
    assert exc.value.code == "CHECKLIST_TEMPLATE_INVALID"


def test_a_checklist_photo_upload_takes_pictures_only(boss):
    from apps.core import files

    with pytest.raises(BusinessRuleError) as exc:
        files.detect_type(b"%PDF-1.4\n%x\n", "a.pdf", "CHECKLIST_PHOTO")
    assert exc.value.code == "FILE_TYPE_NOT_ALLOWED"
    assert files.detect_type(b"%PDF-1.4\n%x\n", "a.pdf", "APPLICATION_DOC")[1] == "pdf"
