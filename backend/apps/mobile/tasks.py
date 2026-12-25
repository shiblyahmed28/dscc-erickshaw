"""``GET /mobile/tasks/`` (M2.2): the officer's open tasks; each is done in the web portal."""

from typing import Any

from apps.notify import catalogue
from apps.workflow import approval_selectors

PERMISSION = "page.approvals"  # the same as the ``can_view_tasks`` flag
LIMIT = 50


def build(user: Any) -> dict[str, Any]:
    seen: dict[Any, dict[str, Any]] = {}
    for view, mine in (("mine", True), ("unclaimed", False)):
        for task in approval_selectors.visible_tasks(user, view)[:LIMIT]:
            app = task.application
            seen.setdefault(
                task.pk,
                {
                    "id": str(task.pk),
                    "title_bn": task.step.name_bn,
                    "title_en": task.step.name_en,
                    "application_no": app.application_no,
                    "step_no": task.step.step_no,
                    "due_on": task.due_on.isoformat() if task.due_on else None,
                    "overdue": task.sla_state == "RED",
                    "mine": mine,
                    "web_url": catalogue.absolute(f"/officer/approvals/{task.pk}"),
                },
            )
    return {"results": list(seen.values())[:LIMIT]}
