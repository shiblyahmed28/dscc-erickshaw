"""Rejection and appeal-decision letters (Rule 4(6), 4(7)) as bilingual PDFs, and the deadlines
they state. The deadlines use the rule values of the **decision day**, so a later rule change never
moves a letter that was already sent."""

from datetime import date
from typing import Any

from django.utils import timezone

from apps.compliance.documents import date_bn, date_en
from apps.core import calendar, pdf, rules
from apps.core.i18n import bn_digits
from apps.core.models import File

from .enums import LICENCE_TYPES
from .models import Application


def decision_day(app: Application) -> date:
    return timezone.localtime(app.decided_at or timezone.now()).date()


def notice_due_on(app: Application) -> date:
    """Last day to send the rejection notice: REJECTION_NOTICE_WD working days after the decision"""
    day = decision_day(app)
    return calendar.add_working_days(day, rules.int_("REJECTION_NOTICE_WD", day))


def appeal_deadline(app: Application) -> date:
    """Last day to appeal: APPEAL_WINDOW_WD working days after the decision."""
    day = decision_day(app)
    return calendar.add_working_days(day, rules.int_("APPEAL_WINDOW_WD", day))


def _pair(d: date) -> dict[str, str]:
    return {"bn": date_bn(d), "en": date_en(d)}


def render_rejection_letter(app: Application, *, actor: Any = None) -> File:
    person = app.applicant_person
    ctx = {
        "application_no": app.application_no,
        # Rule 4 is about registrations: a licence has no chassis and is not decided under it
        "licence": app.type in LICENCE_TYPES,
        "type": app.type,
        "applicant_bn": person.name_bn if person else "",
        "applicant_en": person.name_en if person else "",
        "decided": _pair(decision_day(app)),
        "reason_bn": app.decision_reason_bn,
        "reason_en": app.decision_reason_en,
        "deadline": _pair(appeal_deadline(app)),
        "window": rules.int_("APPEAL_WINDOW_WD", decision_day(app)),
        "window_bn": bn_digits(rules.int_("APPEAL_WINDOW_WD", decision_day(app))),
        "chassis_no": app.vehicle.chassis_no if app.vehicle else "",
    }
    return pdf.render(
        "pdf/rejection_letter.html",
        ctx,
        actor=actor,
        name=f"rejection-{app.application_no}.pdf",
        app="workflow",
    )


def render_appeal_letter(appeal: Any, *, actor: Any = None) -> File:
    app = appeal.application
    person = app.applicant_person
    ctx = {
        "appeal_no": appeal.appeal_no,
        "application_no": app.application_no,
        # Rule 4 is about registrations: a licence has no chassis and is not decided under it
        "licence": app.type in LICENCE_TYPES,
        "applicant_bn": person.name_bn if person else "",
        "applicant_en": person.name_en if person else "",
        "filed": _pair(appeal.filed_on),
        "decided": _pair(timezone.localtime(appeal.decided_at).date()),
        "decision": appeal.decision,
        "note": appeal.decision_note,
        "reason_bn": app.decision_reason_bn,
        "reason_en": app.decision_reason_en,
    }
    return pdf.render(
        "pdf/appeal_letter.html",
        ctx,
        actor=actor,
        name=f"appeal-{appeal.appeal_no}.pdf",
        app="workflow",
    )
