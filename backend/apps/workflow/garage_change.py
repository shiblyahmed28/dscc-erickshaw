"""The verification officer changes the garage the applicant chose (W7.1, REVISION_W §3).

The operating zone is the garage's zone (Rule 9(2)), so a garage in another zone also moves the
application and the vehicle to that zone: the officers of that zone take it over. Only an approved
garage can be chosen; the change is audited with its reason and shown in the application's events.
History is kept: the vehicle's old garage link is closed, not deleted.
"""

from typing import Any

from django.db import transaction
from django.db.models import Q

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.geo import selectors as geo_selectors
from apps.geo.enums import GarageStatus
from apps.geo.models import OpZone

from . import limits
from .enums import OPEN_TASK_STATUSES, ApplicationState, EventType
from .models import Application
from .services import record_event

# only the verification officer holds the permission: it is theirs to change, not the CRO's
CHANGEABLE_IN = (ApplicationState.UNDER_DSCC_VERIFICATION,)


def change_garage(
    *, actor: Any, application: Application, garage_id: Any, reason: str, request: Any = None
) -> Application:
    reason = reason.strip()
    if not reason:
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        vehicle = app.vehicle
        if app.state not in CHANGEABLE_IN or vehicle is None:
            raise BusinessRuleError.from_code("GARAGE_CHANGE_STATE")
        garage = geo_selectors.get_garage(garage_id)
        if garage is None:
            raise BusinessRuleError.from_code("GARAGE_NOT_FOUND")
        current = fleet_selectors.current_garage(vehicle)
        if current is not None and current.garage_id == garage.pk:
            raise BusinessRuleError.from_code("GARAGE_CHANGE_SAME")
        if garage.status != GarageStatus.APPROVED or not garage.is_active:
            raise BusinessRuleError.from_code("GARAGE_NOT_USABLE")
        zone = garage.ward.op_zone
        if zone.pk != app.op_zone_id:  # moving into a full zone is refused here, not at issuance
            OpZone.objects.select_for_update().get(pk=zone.pk)  # of two moves, the second waits
            quota = limits.check_quota(zone, exclude_application=app)
            if quota.full:
                raise BusinessRuleError.from_code("QUOTA_FULL", used=quota.used, quota=quota.quota)
        before = {
            "garage": str(current.garage_id) if current else None,
            "zone": str(app.op_zone_id or ""),
        }
        fleet_services.assign_garage(
            actor=actor, vehicle=vehicle, garage_id=garage.pk, request=request
        )
        vehicle.op_zone = zone
        vehicle.stamp(actor)
        vehicle.save(update_fields=["op_zone", "updated_at", "updated_by"])
        form = dict(app.form_data or {})
        block = dict(form.get("zone_garage") or {})
        block["garage"] = {"mode": "existing", "garage_id": str(garage.pk)}
        block["op_zone_id"] = str(zone.pk)
        form["zone_garage"] = block
        app.form_data = form
        moved = zone.pk != app.op_zone_id
        app.op_zone = zone
        app.stamp(actor)
        app.save()
        if moved:
            # a task named for one officer of the old zone goes back to the role: the officers
            # of the new zone can take it (the old zone's officer no longer sees it)
            for task in app.approval_tasks.filter(
                Q(assignee_user__isnull=False) | Q(claimed_by__isnull=False),
                status__in=OPEN_TASK_STATUSES,
            ):
                task.assignee_user = None
                task.assignee_role = task.step.role
                task.claimed_by = None  # a claim of the old zone's officer goes too
                task.claimed_until = None
                task.stamp(actor)
                task.save()
        record_event(
            application=app,
            event=EventType.COMMENT,
            actor=actor,
            data={
                "garage_changed": True,
                "garage_no": garage.garage_no,
                "zone": zone.code,
                "reason": reason,
            },
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application",
            entity_id=app.pk,
            before=before,
            after={
                "garage": str(garage.pk),
                "zone": str(zone.pk),
                "zone_changed": moved,
                "reason": reason,
            },
            request=request,
        )
    return app
