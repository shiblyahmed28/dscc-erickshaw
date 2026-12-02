"""Outside reasons to refuse a new service or renewal (X4.1: an unpaid traffic fine).

``enforcement`` sits above ``workflow``, so it registers its check here (as gates do); workflow
only asks. A check raises ``BusinessRuleError`` naming the reason for staff. A citizen never gets
that reason: they get the neutral refusal (AGENTS.md rule 19)."""

from collections.abc import Callable
from typing import Any

from apps.core.exceptions import BusinessRuleError

from .enums import Channel
from .steps import neutral_issue

# (vehicle, licence) -> raises when something blocks it
ServiceBlock = Callable[[Any, Any], None]

_checks: list[ServiceBlock] = []


def register(check: ServiceBlock) -> None:
    if check not in _checks:
        _checks.append(check)


def require_clear(
    *, actor: Any, channel: str = "", vehicle: Any = None, licence: Any = None
) -> None:
    """Refuse when a registered check blocks this vehicle or licence."""
    for check in _checks:
        try:
            check(vehicle, licence)
        except BusinessRuleError:
            if getattr(actor, "user_type", "") == "CITIZEN" or channel == Channel.ONLINE:
                issue = neutral_issue()
                raise BusinessRuleError(
                    issue["code"], issue["message_bn"], issue["message_en"]
                ) from None
            raise
