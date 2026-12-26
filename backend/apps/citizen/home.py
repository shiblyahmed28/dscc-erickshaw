"""``GET /citizen/home/`` (M3.1): what the mobile app's home screen shows, in one answer.

The to-do list is the web dashboard's: the applications that wait for the citizen (X9.4) and the
unpaid bills no application already asks for (a fine, a yearly renewal). The app only draws it."""

from typing import Any

from apps.core import city
from apps.finance import selectors as finance_selectors
from apps.finance.enums import OPEN_INVOICE_STATUSES
from apps.notify import labels
from apps.notify import services as notify_services
from apps.workflow.enums import ApplicationState, StepStatus

from . import selectors
from .next_actions import CATALOGUE, NONE, target_for

CURRENT_LIMIT = 5


def _progress(app: Any) -> tuple[int, int]:
    """(the step it is at, how many steps); (0, 0) before the steps exist."""
    statuses = [
        st.status
        for st in app.workflow_steps.order_by("step_no", "created_at")
        if st.status not in (StepStatus.SKIPPED, StepStatus.CANCELLED)
    ]
    if not statuses:
        return 0, 0
    done = sum(1 for status in statuses if status == StepStatus.DONE)
    return min(done + 1, len(statuses)), len(statuses)


def _application_item(app: Any, step: dict[str, Any]) -> dict[str, Any]:
    service = labels.pair(labels.TYPE, app.type)
    return {
        "code": step["code"],
        "title_bn": step["title_bn"],
        "title_en": step["title_en"],
        "text_bn": step["text_bn"],
        "text_en": step["text_en"],
        "reference": app.application_no or "",
        "service_bn": service["bn"],
        "service_en": service["en"],
        "amount": step["amount"],
        "due_at": step["due_at"],
        "appointment": step["appointment"],
        "button": step["button"],
    }


def _pay_target(invoice: Any) -> str:
    return f"/dues/{invoice.pk}/pay"


def _case_numbers(invoices: list[Any]) -> dict[Any, str]:
    """A fine is known by its case number, not by its invoice number."""
    from apps.enforcement.models import EnfCase

    rows = EnfCase.objects.filter(fine_invoice__in=invoices)
    return dict(rows.values_list("fine_invoice_id", "case_no"))


def _bill_item(invoice: Any, reference: str) -> dict[str, Any]:
    kind = labels.pair(labels.INVOICE_KIND, invoice.kind)
    _, _, button_bn, button_en = CATALOGUE["PAY_FEE"]
    line = invoice.lines.first()
    return {
        "code": "PAY_BILL",
        "title_bn": kind["bn"],
        "title_en": kind["en"],
        "text_bn": line.description_bn if line else "",
        "text_en": line.description_en if line else "",
        "reference": reference,
        "service_bn": "",
        "service_en": "",
        "amount": str(invoice.total - invoice.paid_total),
        "due_at": invoice.due_date,
        "appointment": None,
        "button": {
            "label_bn": button_bn,
            "label_en": button_en,
            "target": _pay_target(invoice),
        },
    }


def _current_item(app: Any, step: dict[str, Any]) -> dict[str, Any]:
    service = labels.pair(labels.TYPE, app.type)
    at, total = _progress(app)
    return {
        "id": app.pk,
        "application_no": app.application_no or "",
        "service_bn": service["bn"],
        "service_en": service["en"],
        "title_bn": step["title_bn"],
        "title_en": step["title_en"],
        "step": at,
        "steps": total,
        "target": target_for(app, step["code"] if step["code"] == "FILL_FORM" else ""),
    }


def build(user: Any) -> dict[str, Any]:
    rows = selectors.with_next_step(user)
    waiting = selectors.waiting_for_citizen(rows)
    asked = {step["button"]["target"] for _, step in waiting if step["button"]}
    own = finance_selectors.own_invoices(user)
    slips = finance_selectors.slip_pending_ids(own)  # paid at the bank, waiting to be verified
    bills = [
        invoice
        for invoice in own.filter(status__in=OPEN_INVOICE_STATUSES).order_by(
            "due_date", "created_at"
        )
        if invoice.pk not in slips and _pay_target(invoice) not in asked
    ]
    # the form opens when its fee is paid: until then the bill is the one thing to do, not both
    billed = {bill.application_id for bill in bills}
    todo = [
        _application_item(app, step)
        for app, step in waiting
        if not (app.state == ApplicationState.DRAFT and app.pk in billed)
    ]
    cases = _case_numbers(bills)
    todo += [_bill_item(bill, cases.get(bill.pk, bill.invoice_no)) for bill in bills]
    current = sorted(
        (r for r in rows if r[1]["blocking_party"] != NONE),
        key=lambda r: r[0].updated_at,
        reverse=True,
    )
    return {
        "profile_complete": user.person_id is not None,
        "unread": notify_services.unread_count(user),
        "hotline": city.get_city().hotline,
        "todo": todo,
        "current": [_current_item(app, step) for app, step in current[:CURRENT_LIMIT]],
    }
