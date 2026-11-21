"""What a user may see in the reports: zones for the flow numbers (applications, revenue, scans),
vehicles for the stock numbers. ``page.dashboard`` is the permission everything hangs on."""

from typing import Any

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
    return sorted(ids)


def scope_key(user: Any, permission: str = DASHBOARD) -> str:
    """A stable text for the user's scope, used to share cache entries between equal scopes."""
    scopes = effective_access(user).scopes_for(permission)
    return (
        ";".join(sorted(f"{s.type}:{','.join(sorted(map(str, s.ids)))}" for s in scopes)) or "none"
    )
