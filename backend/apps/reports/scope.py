"""What a user may see in the reports: zones for the flow numbers (applications, revenue, scans),
vehicles for the stock numbers. ``page.dashboard`` is the permission everything hangs on."""

from typing import Any
from uuid import UUID

from apps.geo.models import Ward
from apps.iam.enums import ScopeType
from apps.iam.selectors import effective_access

DASHBOARD = "page.dashboard"


def zone_scope(user: Any, permission: str = DASHBOARD) -> list[str] | None:
    """Operating-zone ids the user may report on: ``None`` means every zone (scope ALL), an empty
    list means none. A ward scope reaches the zone of the ward."""
    scopes = effective_access(user).scopes_for(permission)
    if not scopes:
        return []
    if any(s.type == ScopeType.ALL for s in scopes):
        return None
    ids: set[str] = set()
    for s in scopes:
        if s.type == ScopeType.OP_ZONE:
            ids.update(str(i) for i in s.ids)
        elif s.type == ScopeType.WARD:
            ids.update(
                str(z)
                for z in Ward.objects.filter(pk__in=s.ids).values_list("op_zone_id", flat=True)
            )
        elif s.type == ScopeType.POLICE_DIVISION:
            from apps.police.models import PoliceDivisionWard

            ward_ids = PoliceDivisionWard.objects.filter(
                division_id__in=[UUID(str(value)) for value in s.ids]
            ).values("ward_id")
            ids.update(
                str(z)
                for z in Ward.objects.filter(pk__in=ward_ids).values_list("op_zone_id", flat=True)
            )
    return sorted(ids)


def division_scope(user: Any, permission: str = DASHBOARD) -> list[str] | None:
    """Police-division ids the user may report on; ``None`` means scope ALL."""
    scopes = effective_access(user).scopes_for(permission)
    if not scopes:
        return []
    if any(s.type == ScopeType.ALL for s in scopes):
        return None

    from apps.police.models import PoliceDivisionWard

    ids: set[str] = set()
    ward_ids: set[str] = set()
    zone_ids: set[str] = set()
    for scope in scopes:
        if scope.type == ScopeType.POLICE_DIVISION:
            ids.update(str(i) for i in scope.ids)
        elif scope.type == ScopeType.WARD:
            ward_ids.update(str(i) for i in scope.ids)
        elif scope.type == ScopeType.OP_ZONE:
            zone_ids.update(str(i) for i in scope.ids)

    if zone_ids:
        ward_ids.update(
            str(i)
            for i in Ward.objects.filter(
                op_zone_id__in=[UUID(value) for value in zone_ids]
            ).values_list("pk", flat=True)
        )
    if ward_ids:
        ids.update(
            str(i)
            for i in PoliceDivisionWard.objects.filter(
                ward_id__in=[UUID(value) for value in ward_ids]
            ).values_list("division_id", flat=True)
        )
    return sorted(ids)


def scope_key(user: Any, permission: str = DASHBOARD) -> str:
    """A stable text for the user's scope, used to share cache entries between equal scopes."""
    scopes = effective_access(user).scopes_for(permission)
    return (
        ";".join(sorted(f"{s.type}:{','.join(sorted(map(str, s.ids)))}" for s in scopes)) or "none"
    )
