"""The PDF of a signed checklist run (X3.3): city identity, application, every section and item
with its answer, limit, points and photo, the totals and the result. It prints what was stored at
signing, never today's settings."""

import base64
import logging
from decimal import Decimal
from typing import Any

from django.utils import timezone

from apps.core import pdf, photos
from apps.core.bangla_calendar import format_gregorian_bn
from apps.core.i18n import bn_digits

from .enums import ChecklistItemType, ChecklistKind, ChecklistResult
from .models import ChecklistRun

logger = logging.getLogger(__name__)
TEMPLATE = "pdf/checklist.html"

KIND_TITLES: dict[str, tuple[str, str]] = {
    ChecklistKind.FACTORY: ("কারখানা পরিদর্শন চেকলিস্ট", "Factory visit checklist"),
    ChecklistKind.MODEL_TEST: ("মডেল পরীক্ষার চেকলিস্ট", "Model test checklist"),
    ChecklistKind.DL_EXAM: ("ড্রাইভিং পরীক্ষার নম্বরপত্র", "Driving exam score sheet"),
    ChecklistKind.GARAGE_SITE: ("গ্যারেজ পরিদর্শন চেকলিস্ট", "Garage site checklist"),
    ChecklistKind.CHARGING_SITE: ("চার্জিং পয়েন্ট পরিদর্শন চেকলিস্ট", "Charging point checklist"),
}


def _number(value: Any) -> str:
    """A number for the Bangla paper: ``24.50`` is printed ২৪.৫."""
    if value is None or value == "":
        return ""
    return bn_digits(f"{Decimal(str(value)):.2f}".rstrip("0").rstrip("."))


def _photo(file: Any) -> str:
    if file is None:
        return ""
    try:
        data = photos.read_image(file)  # whole or not at all
    except Exception:  # a missing picture must not stop the paper
        logger.warning("checklist photo %s not readable", file.pk)
        return ""
    return f"data:{file.mime_type};base64,{base64.b64encode(data).decode()}"


def _answer_text(item: Any, answer: Any) -> str:
    if answer is None:
        return "—"
    if item.item_type == ChecklistItemType.YES_NO:
        if answer.value_yes is None:
            return "—"
        return "হ্যাঁ" if answer.value_yes else "না"
    if item.item_type == ChecklistItemType.TEXT:
        return answer.value_text or "—"
    if answer.value_number is None:
        return "—"
    unit = f" {item.unit}" if item.unit else ""
    return f"{_number(answer.value_number)}{unit}"


def _limit_text(item: Any, answer: Any) -> str:
    if item.item_type == ChecklistItemType.SCORE:
        return f"{_number(0)}-{_number(item.max_score)}"
    if item.item_type != ChecklistItemType.NUMBER or answer is None:
        return ""
    low, high = answer.limit_min, answer.limit_max
    if low is not None and high is not None:
        return f"{_number(low)}-{_number(high)}"
    if high is not None:
        return f"≤ {_number(high)}"
    return f"≥ {_number(low)}" if low is not None else ""


def context(run: ChecklistRun) -> dict[str, Any]:
    answers = {a.item_id: a for a in run.answers.select_related("photo")}
    summaries = {s["code"]: s for s in (run.summary or {}).get("sections", [])}
    sections = []
    for section in run.template.sections.prefetch_related("items"):
        rows = []
        for item in section.items.all():
            answer = answers.get(item.pk)
            rows.append(
                {
                    "name_bn": item.name_bn,
                    "name_en": item.name_en,
                    "answer": _answer_text(item, answer),
                    "limit": _limit_text(item, answer),
                    "failed": bool(answer and answer.passed is False),
                    "points": _number(answer.points) if answer else "",
                    "max_points": _number(answer.max_points) if answer else "",
                    "remarks": answer.remarks if answer else "",
                    "photo": _photo(answer.photo) if answer else "",
                }
            )
        summary = summaries.get(section.code, {})
        sections.append(
            {
                "name_bn": section.name_bn,
                "name_en": section.name_en,
                "percent": _number(summary.get("percent")),
                "pass_mark": _number(summary.get("pass_mark")),
                "passed": summary.get("passed", True),
                "items": rows,
            }
        )
    app = run.application
    person = app.applicant_person
    user = run.filled_by
    title = KIND_TITLES[run.template.kind]
    signed = timezone.localtime(run.signed_at) if run.signed_at else None
    passed = run.result == ChecklistResult.PASS
    return {
        "title_bn": title[0],
        "title_en": title[1],
        "template_name_bn": run.template.name_bn,
        "template_name_en": run.template.name_en,
        "version": bn_digits(run.template.version),
        "application_no": app.application_no,
        "applicant_bn": person.name_bn if person else "",
        "applicant_en": person.name_en if person else "",
        "signed_on_bn": format_gregorian_bn(signed.date()) if signed else "",
        "signed_on_en": signed.strftime("%d %B %Y %H:%M") if signed else "",
        "filled_by": (user.full_name_bn or user.full_name_en or user.email) if user else "",
        "designation": user.designation_bn if user else "",
        "sections": sections,
        "total": _number(run.total_points),
        "max_total": _number(run.max_points),
        "percent": _number(run.percent),
        "pass_mark": _number((run.summary or {}).get("pass_mark")),
        "passed": passed,
        "result_bn": "উত্তীর্ণ" if passed else "অনুত্তীর্ণ",
        "result_en": "PASS" if passed else "FAIL",
    }


def render(run: ChecklistRun, *, actor: Any) -> Any:
    return pdf.render(
        TEMPLATE,
        context(run),
        actor=actor,
        name=f"checklist_{run.application.application_no}_{run.template.kind}.pdf",
        app="licensing",
    )
