"""The garage inspector's list of site visits (X7.2).

The garage inspector visits the premises and fills the site's checklist (``GARAGE_SITE`` and/or
``CHARGING_SITE``); the CRO then decides. The inspector's screen is the list of the garage
applications they may reach — the ones waiting for the visit.

The list is **scoped** like every application (``selectors.scope_applications``): what is out of
the officer's reach is not in the list at all. The applicant is shown in full (ADR-X01): nothing
is masked on a staff screen.
"""

from typing import Any

from apps.workflow import selectors as workflow_selectors

from . import enums, kinds


def rows_for(user: Any) -> list[dict[str, Any]]:
    """The garage applications the inspector may reach, newest first.

    Each row carries what the inspector needs to choose one: the number, the state, the
    applicant's name, what the application asks for (the garage, the charging point, or both) and
    the checklist kinds they are to fill."""
    qs = workflow_selectors.scope_applications(user, "page.applications").filter(type=enums.TYPE)
    out: list[dict[str, Any]] = []
    for app in qs.select_related("applicant_person").order_by("-created_at")[:100]:
        sections = (app.form_data or {}).get("sections") or {}
        request = sections.get("request") or {}
        out.append(
            {
                "id": str(app.pk),
                "application_no": app.application_no,
                "state": app.state,
                "applicant_name": (
                    app.applicant_person.name_bn if app.applicant_person is not None else ""
                ),
                "wants_garage": bool(request.get("wants_garage")),
                "wants_charging": bool(request.get("wants_charging")),
                "checklist_kinds": list(kinds.checklist_kinds(app)),
            }
        )
    return out
