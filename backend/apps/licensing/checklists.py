"""Scored checklists (X3.3): versioned templates, runs filled for an application, signing.

A template is never edited: a change publishes the next version, and a run keeps the version it was
started with. Limits and pass marks that name a setting are read **when the run is signed** and
stored on the answers and the run, so a later change of a setting never rewrites a signed result.
A signed run is frozen; its PDF is made after the commit.
"""

import re
from collections.abc import Callable, Iterable, Mapping
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from apps.core import audit, settings_registry, settings_store
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import File
from apps.workflow.enums import LICENCE_TYPES
from apps.workflow.models import Application

from . import committees, scoring
from .appointments import licence_kind_of
from .enums import (
    CHECKLISTS_OF_KIND,
    AppointmentStatus,
    ChecklistItemType,
    ChecklistKind,
    ChecklistResult,
    ChecklistRunStatus,
    is_open_for_work,
)
from .models import (
    Appointment,
    ChecklistAnswer,
    ChecklistRun,
    ChecklistSection,
    ChecklistTemplate,
    ChecklistTemplateItem,
)

ITEM_SETTING_FIELDS = ("min_setting", "max_setting", "tolerance_setting")
# section and item codes are joined as "section.item", so neither may hold a "." or a space
CODE_PATTERN = re.compile(r"[a-z0-9_]{1,40}")
# the largest number a column here holds
MAX_NUMBER = Decimal("100000000")


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def _bad(why: str) -> BusinessRuleError:
    return _err("CHECKLIST_TEMPLATE_INVALID", why=why)


# ------------------------------------------------------------------ settings-backed numbers


def _parse(value: Any) -> Decimal | None:
    """A finite number below what a column holds, else None."""
    if value is None or value == "":
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    # copy_abs, not abs: abs() overflows on an exponent such as 1e1000000
    return number if number.is_finite() and number.copy_abs() < MAX_NUMBER else None


def _decimal(value: Any) -> Decimal | None:
    """A typed number as its column stores it (two places), so every check sees what is kept."""
    number = _parse(value)
    if number is None:
        return None
    number = number.quantize(scoring.CENT, rounding=ROUND_HALF_UP)
    return number if number.copy_abs() < MAX_NUMBER else None


def setting_number(key: str, on: date) -> Decimal:
    number = _parse(settings_store.get_value(key, on=on))
    if number is None:
        raise _bad(f"the setting {key} has no number")
    return number


def _check_setting_key(key: str) -> str:
    if not key:
        return ""
    definition = settings_registry.get_def(key)
    if definition is None or definition.type not in (
        settings_registry.INT,
        settings_registry.DECIMAL,
    ):
        raise _bad(f"{key} is not a number setting")
    return key


def limits_of(item: ChecklistTemplateItem, on: date) -> tuple[Decimal | None, Decimal | None]:
    """The (lowest, highest) accepted reading of a NUMBER item on ``on``: the target ± the
    tolerance setting, else the named settings, else the fixed values."""
    if item.target_value is not None:
        spread = item.target_value * setting_number(item.tolerance_setting, on) / scoring.HUNDRED
        return (
            (item.target_value - spread).quantize(scoring.CENT),
            (item.target_value + spread).quantize(scoring.CENT),
        )
    low = setting_number(item.min_setting, on) if item.min_setting else item.min_value
    high = setting_number(item.max_setting, on) if item.max_setting else item.max_value
    return low, high


def pass_mark_of(fixed: Decimal | None, setting: str, on: date) -> Decimal | None:
    return setting_number(setting, on) if setting else fixed


# X6.3: the kinds whose sections must all carry a pass mark. A section without one would pass
# everybody, so the kind's own pass mark (a setting) decides it instead.
SECTION_PASS_FALLBACK: dict[str, str] = {
    ChecklistKind.DL_EXAM: "DL_EXAM_PASS_PERCENT",
}


def section_pass_mark(kind: str, section: Any, template: Any, on: date) -> Decimal | None:
    """The pass mark of one section: its own (a fixed percent or a setting) or, for a kind that
    needs one, the kind's own setting. A section with no mark in a kind that has no fallback
    passes on its items alone."""
    own = pass_mark_of(section.pass_percent, section.pass_setting, on)
    if own is not None:
        return own
    fallback = SECTION_PASS_FALLBACK.get(str(kind))
    if fallback is None:
        return None
    # the template's own mark first (a published template may carry a different setting)
    if template.pass_setting:
        return pass_mark_of(None, template.pass_setting, on)
    return pass_mark_of(None, fallback, on)


# ------------------------------------------------------------------ templates


def current_template(kind: str) -> ChecklistTemplate | None:
    return ChecklistTemplate.objects.filter(kind=kind, is_current=True).first()


def _percent_field(value: Any, where: str) -> Decimal | None:
    number = _decimal(value)
    if value not in (None, "") and (number is None or not 0 <= number <= 100):
        raise _bad(f"{where}: the pass mark is a percent from 0 to 100")
    return number


def _text(data: Mapping[str, Any], key: str, where: str, limit: int) -> str:
    value = str(data.get(key) or "").strip()
    if not value:
        raise _bad(f"{where}: {key} is empty")
    return value[:limit]


def _code(data: Mapping[str, Any], where: str) -> str:
    code = _text(data, "code", where, 41)
    if not CODE_PATTERN.fullmatch(code):
        raise _bad(f"{where}: the code takes small letters, digits and _ only (up to 40)")
    return code


def _clean_item(data: Any, where: str) -> dict[str, Any]:
    if not isinstance(data, Mapping):
        raise _bad(f"{where}: not an item")
    kind = str(data.get("item_type") or "")
    if kind not in ChecklistItemType.values:
        raise _bad(f"{where}: unknown item type")
    out: dict[str, Any] = {
        "code": _code(data, where),
        "name_bn": _text(data, "name_bn", where, 200),
        "name_en": _text(data, "name_en", where, 200),
        "item_type": kind,
        "unit": str(data.get("unit") or "")[:10],
        "is_mandatory": bool(data.get("is_mandatory", True)),
        "photo_required": bool(data.get("photo_required", False)),
    }
    weight = _decimal(data.get("weight", 1))
    if weight is None or weight <= 0 or weight > 1000:
        raise _bad(f"{where}: the weight is a number above 0")
    out["weight"] = weight
    if kind == ChecklistItemType.SCORE:
        top = _decimal(data.get("max_score"))
        if top is None or top <= 0 or top > 1000:
            raise _bad(f"{where}: a score item needs its highest score")
        out["max_score"] = top
    if kind == ChecklistItemType.NUMBER:
        for name in ("min_value", "max_value", "target_value"):
            out[name] = _decimal(data.get(name))
            if data.get(name) not in (None, "") and out[name] is None:
                raise _bad(f"{where}: {name} is not a number")
        for name in ITEM_SETTING_FIELDS:
            out[name] = _check_setting_key(str(data.get(name) or ""))
        if (out["target_value"] is None) != (not out["tolerance_setting"]):
            raise _bad(f"{where}: a target needs a tolerance setting, and only then")
        for fixed, setting in (("min_value", "min_setting"), ("max_value", "max_setting")):
            if out[fixed] is not None and out[setting]:
                raise _bad(f"{where}: give a number or a setting for {fixed}, not both")
        if out["target_value"] is not None and any(
            out[n] not in (None, "")
            for n in ("min_value", "max_value", "min_setting", "max_setting")
        ):
            raise _bad(f"{where}: a target has no other limit")
        has_limit = out["target_value"] is not None or any(
            out[n] not in (None, "")
            for n in ("min_value", "max_value", "min_setting", "max_setting")
        )
        if not has_limit:
            raise _bad(f"{where}: a measured item needs a limit")
        low, high = out["min_value"], out["max_value"]
        if low is not None and high is not None and low > high:
            raise _bad(f"{where}: the lowest value is above the highest")
    return out


@transaction.atomic
def publish_template(
    *,
    actor: Any,
    kind: str,
    name_bn: str,
    name_en: str,
    sections: Iterable[Mapping[str, Any]],
    pass_percent: Any = None,
    pass_setting: str = "",
    request: Any = None,
) -> ChecklistTemplate:
    """Publish the next version of a kind's template and make it the current one."""
    if kind not in ChecklistKind.values:
        raise _bad("unknown kind")
    if not name_bn.strip() or not name_en.strip():
        raise _bad("the names are empty")
    cleaned: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    for number, raw in enumerate(sections, start=1):
        where = f"section {number}"
        if not isinstance(raw, Mapping):
            raise _bad(f"{where}: not a section")
        if not isinstance(raw.get("items") or [], list):
            raise _bad(f"{where}: items is a list")
        section = {
            "code": _code(raw, where),
            "name_bn": _text(raw, "name_bn", where, 150),
            "name_en": _text(raw, "name_en", where, 150),
            "pass_percent": _percent_field(raw.get("pass_percent"), where),
            "pass_setting": _check_setting_key(str(raw.get("pass_setting") or "")),
        }
        items = [
            _clean_item(item, f"{where}, item {i}")
            for i, item in enumerate(raw.get("items") or [], start=1)
        ]
        if section["pass_percent"] is not None and section["pass_setting"]:
            raise _bad(f"{where}: give a pass mark or a setting, not both")
        if not items:
            raise _bad(f"{where}: no items")
        if len({i["code"] for i in items}) != len(items):
            raise _bad(f"{where}: two items share a code")
        cleaned.append((section, items))
    if not cleaned:
        raise _bad("no sections")
    if len({s["code"] for s, _ in cleaned}) != len(cleaned):
        raise _bad("two sections share a code")

    if pass_percent not in (None, "") and pass_setting:
        raise _bad("overall: give a pass mark or a setting, not both")

    versions = ChecklistTemplate.objects.select_for_update().filter(kind=kind)
    list(versions.values_list("pk", flat=True))  # lock the kind's rows
    latest = versions.aggregate(n=Max("version"))["n"] or 0
    versions.filter(is_current=True).update(is_current=False, updated_at=timezone.now())
    template = ChecklistTemplate(
        kind=kind,
        version=latest + 1,
        name_bn=name_bn.strip()[:150],
        name_en=name_en.strip()[:150],
        is_current=True,
        pass_percent=_percent_field(pass_percent, "overall"),
        pass_setting=_check_setting_key(pass_setting),
    )
    template.stamp(actor)
    try:
        with transaction.atomic():
            template.save()
    except IntegrityError:
        raise ConflictError.from_code("CHECKLIST_TEMPLATE_BUSY") from None
    for order, (section_data, items) in enumerate(cleaned, start=1):
        row = ChecklistSection(template=template, sort_order=order, **section_data)
        row.stamp(actor)
        row.save()
        for position, item_data in enumerate(items, start=1):
            item = ChecklistTemplateItem(section=row, sort_order=position, **item_data)
            item.stamp(actor)
            item.save()
    audit.record(
        actor=actor,
        action=AuditAction.CONFIG_CHANGE,
        entity="licensing.checklist_template",
        entity_id=template.pk,
        after={
            "kind": kind,
            "version": template.version,
            "sections": [s["code"] for s, _ in cleaned],
            "items": sum(len(i) for _, i in cleaned),
        },
        request=request,
    )
    return template


# ------------------------------------------------------------------ runs


def kinds_for(app: Application) -> tuple[str, ...]:
    return CHECKLISTS_OF_KIND.get(licence_kind_of(app), ())


# X7.2: an application may need **more than one** checklist kind, and which ones it needs can
# depend on what the applicant asked for (a garage and/or a charging point). A module registers
# its own resolver here and the engine asks the module; an application with no resolver keeps the
# one kind of ``CHECKLISTS_OF_KIND``.
_ChecklistKinds = Callable[[Application], tuple[str, ...]]
_checklist_kinds: dict[str, _ChecklistKinds] = {}


def register_kinds(application_type: str, kinds: _ChecklistKinds) -> None:
    """A module says which checklist kinds its application needs. The callback gets the
    application and answers with the kinds, in order."""
    _checklist_kinds[str(application_type)] = kinds


def kinds_for_application(app: Application) -> tuple[str, ...]:
    """The checklist kinds this application needs: the module's own answer when it registered
    one, else the one kind of its licence."""
    rule = _checklist_kinds.get(str(app.type))
    if rule is not None:
        return tuple(k for k in rule(app) if k)
    return kinds_for(app)


def _open_application(application_id: Any) -> Application:
    app = Application.objects.select_for_update().get(pk=application_id)
    if app.type not in LICENCE_TYPES or not is_open_for_work(app):
        raise _err("APPOINTMENT_APPLICATION_NOT_OPEN")
    return app


@transaction.atomic
def start_run(
    *,
    actor: Any,
    application: Application,
    kind: str,
    appointment: Appointment | None = None,
    request: Any = None,
) -> ChecklistRun:
    """A draft of the kind's current template for an application under review."""
    app = _open_application(application.pk)
    if kind not in kinds_for_application(app):
        raise _err("CHECKLIST_KIND_INVALID")
    committees.require_documents_approved(app)
    template = current_template(kind)
    if template is None:
        raise _err("CHECKLIST_NO_TEMPLATE")
    if appointment is not None and (
        appointment.application_id != app.pk or appointment.status == AppointmentStatus.CANCELLED
    ):
        raise _err("CHECKLIST_KIND_INVALID")
    if ChecklistRun.objects.filter(
        application=app, template__kind=kind, status=ChecklistRunStatus.DRAFT
    ).exists():
        raise ConflictError.from_code("CHECKLIST_DRAFT_EXISTS")
    run = ChecklistRun(template=template, application=app, appointment=appointment, filled_by=actor)
    run.stamp(actor)
    run.save()
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="licensing.checklist_run",
        entity_id=run.pk,
        after={"application": str(app.pk), "kind": kind, "version": template.version},
        request=request,
    )
    return run


def _locked_draft(run: ChecklistRun) -> ChecklistRun:
    """Lock the application, then the run, which must still be a draft."""
    _open_application(run.application_id)
    locked = (
        ChecklistRun.objects.select_for_update(of=("self",))
        .select_related("template")
        .get(pk=run.pk)
    )
    if locked.status != ChecklistRunStatus.DRAFT:
        raise ConflictError.from_code("CHECKLIST_SIGNED")
    return locked


def items_of(template: ChecklistTemplate) -> dict[str, ChecklistTemplateItem]:
    """``"section.item"`` → item."""
    rows = ChecklistTemplateItem.objects.filter(section__template=template).select_related(
        "section"
    )
    return {f"{i.section.code}.{i.code}": i for i in rows}


def _photo(actor: Any, answer: ChecklistAnswer | None, file_id: Any) -> File | None:
    """The picture attached to an answer: one already on it, or an image the actor uploaded for a
    checklist."""
    if not file_id:
        return None
    if answer is not None and str(answer.photo_id) == str(file_id):
        return answer.photo
    file = File.objects.filter(
        pk=file_id, uploaded_by=actor, purpose=FilePurpose.CHECKLIST_PHOTO
    ).first()
    if file is None or not file.mime_type.startswith("image/"):
        raise _err("CHECKLIST_PHOTO_INVALID")
    return file


def _values(item: ChecklistTemplateItem, entry: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"value_yes": None, "value_number": None, "value_text": ""}
    invalid = _err(
        "CHECKLIST_VALUE_INVALID",
        # an exam sheet has one "mark" in every section: the section tells them apart
        item_bn=f"{item.section.name_bn} · {item.name_bn}",
        item_en=f"{item.section.name_en} · {item.name_en}",
    )
    if item.item_type == ChecklistItemType.YES_NO:
        value = entry.get("yes")
        if value is not None and not isinstance(value, bool):
            raise invalid
        out["value_yes"] = value
    elif item.item_type in (ChecklistItemType.SCORE, ChecklistItemType.NUMBER):
        raw = entry.get("number")
        number = _decimal(raw)
        if raw not in (None, "") and number is None:
            raise invalid
        if (
            number is not None
            and item.item_type == ChecklistItemType.SCORE
            and not 0 <= number <= (item.max_score or 0)
        ):
            raise invalid
        # a measured reading is never below zero (a horn at -5 dB would pass a max-only limit),
        # unless the item itself sets a negative lower bound (X10.3 audit, X3.3)
        if (
            number is not None
            and number < 0
            and not (item.min_value is not None and item.min_value < 0)
        ):
            raise invalid
        out["value_number"] = number
    else:
        out["value_text"] = str(entry.get("text") or "").strip()[:1000]
    return out


@transaction.atomic
def save_answers(
    *, actor: Any, run: ChecklistRun, answers: Iterable[Mapping[str, Any]], request: Any = None
) -> ChecklistRun:
    """Store entries ``{item: "section.item", yes|number|text, remarks, photo}`` on a draft."""
    locked = _locked_draft(run)
    items = items_of(locked.template)
    existing = {a.item_id: a for a in locked.answers.select_related("photo")}
    saved: dict[str, Any] = {}
    for entry in answers:
        key = str(entry.get("item") or "")
        item = items.get(key)
        if item is None:
            raise _err("CHECKLIST_ITEM_UNKNOWN")
        old = existing.get(item.pk)
        fields = _values(item, entry)
        fields["remarks"] = str(entry.get("remarks") or "").strip()[:300]
        fields["photo"] = _photo(actor, old, entry.get("photo"))
        row = old or ChecklistAnswer(run=locked, item=item)
        for name, value in fields.items():
            setattr(row, name, value)
        row.stamp(actor)
        row.save()
        existing[item.pk] = row
        saved[key] = {
            "yes": row.value_yes,
            "number": str(row.value_number) if row.value_number is not None else None,
            "text": row.value_text,
            "remarks": row.remarks,
            "photo": str(row.photo_id) if row.photo_id else None,
        }
    locked.filled_by = actor
    locked.stamp(actor)
    locked.save(update_fields=["filled_by", "updated_at", "updated_by"])
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="licensing.checklist_run",
        entity_id=locked.pk,
        after={"answers": saved},
        request=request,
    )
    return locked


def _answered(item: ChecklistTemplateItem, answer: ChecklistAnswer | None) -> bool:
    if answer is None:
        return False
    if item.item_type == ChecklistItemType.YES_NO:
        return answer.value_yes is not None
    if item.item_type == ChecklistItemType.TEXT:
        return bool(answer.value_text)
    return answer.value_number is not None


def missing_items(run: ChecklistRun) -> list[str]:
    """Mandatory items with no answer, and items whose required photo is missing."""
    answers = {a.item_id: a for a in run.answers.all()}
    missing: list[str] = []
    for key, item in sorted(items_of(run.template).items()):
        answer = answers.get(item.pk)
        no_answer = item.is_mandatory and not _answered(item, answer)
        no_photo = item.photo_required and (answer is None or answer.photo_id is None)
        if no_answer or no_photo:
            missing.append(key)
    return missing


def evaluate(run: ChecklistRun, on: date) -> tuple[scoring.RunResult, dict[Any, tuple[Any, Any]]]:
    """Score the run as it stands, with the limits and pass marks in force on ``on``. Returns the
    result and each item's (lowest, highest) limit."""
    answers = {a.item_id: a for a in run.answers.all()}
    limits: dict[Any, tuple[Any, Any]] = {}
    sections: list[scoring.Section] = []
    for section in run.template.sections.prefetch_related("items"):
        items: list[scoring.Item] = []
        for item in section.items.all():
            low = high = None
            if item.item_type == ChecklistItemType.NUMBER:
                low, high = limits_of(item, on)
                limits[item.pk] = (low, high)
            answer = answers.get(item.pk)
            items.append(
                scoring.Item(
                    key=item.code,
                    item_type=item.item_type,
                    weight=item.weight,
                    max_score=item.max_score,
                    low=low,
                    high=high,
                    mandatory=item.is_mandatory,
                    yes=answer.value_yes if answer else None,
                    number=answer.value_number if answer else None,
                    text=answer.value_text if answer else "",
                )
            )
        sections.append(
            scoring.Section(
                key=section.code,
                items=tuple(items),
                pass_mark=section_pass_mark(run.template.kind, section, run.template, on),
            )
        )
    overall = pass_mark_of(run.template.pass_percent, run.template.pass_setting, on)
    return scoring.score(tuple(sections), overall), limits


@transaction.atomic
def sign(*, actor: Any, run: ChecklistRun, request: Any = None) -> ChecklistRun:
    """Check completeness, compute totals and PASS/FAIL with today's limits, and freeze."""
    locked = _locked_draft(run)
    missing = missing_items(locked)
    if missing:
        named = items_of(locked.template)
        raise _err(
            "CHECKLIST_INCOMPLETE",
            items_bn=", ".join(named[key].name_bn for key in missing),
            items_en=", ".join(named[key].name_en for key in missing),
        )
    result, limits = evaluate(locked, timezone.localdate())
    items = items_of(locked.template)
    answers = {a.item_id: a for a in locked.answers.all()}
    for key, item in items.items():
        section_code, item_code = key.split(".", 1)
        scored = result.items[(section_code, item_code)]
        row = answers.get(item.pk) or ChecklistAnswer(run=locked, item=item)
        row.limit_min, row.limit_max = limits.get(item.pk, (None, None))
        row.points, row.max_points, row.passed = scored.points, scored.max_points, scored.passed
        row.stamp(actor)
        row.save()
    locked.status = ChecklistRunStatus.SIGNED
    locked.filled_by = actor
    locked.signed_at = timezone.now()
    locked.total_points = result.points
    locked.max_points = result.max_points
    locked.percent = result.percent
    locked.result = ChecklistResult.PASS if result.passed else ChecklistResult.FAIL
    locked.summary = {
        "pass_mark": str(result.pass_mark) if result.pass_mark is not None else None,
        "sections": [
            {
                "code": s.key,
                "points": str(s.points),
                "max_points": str(s.max_points),
                "percent": str(s.percent),
                "pass_mark": str(s.pass_mark) if s.pass_mark is not None else None,
                "passed": s.passed,
                "failed_items": s.failed_items,
            }
            for s in result.sections
        ],
    }
    locked.stamp(actor)
    locked.save()
    audit.record(
        actor=actor,
        action=AuditAction.SUBMIT,
        entity="licensing.checklist_run",
        entity_id=locked.pk,
        after={
            "result": locked.result,
            "percent": str(locked.percent),
            "application": str(locked.application_id),
        },
        request=request,
    )
    from . import tasks

    run_id = str(locked.pk)
    transaction.on_commit(lambda: tasks.make_checklist_pdf.delay(run_id))
    return locked
