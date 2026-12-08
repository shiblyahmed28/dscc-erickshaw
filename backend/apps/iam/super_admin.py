"""The super administrator (ADR-W-025): one account that can do everything.

* **Designated account.** ``settings.SUPER_ADMIN_EMAIL`` (``.env``, default ``admin@dscc.local``).
  ``ensure()`` makes sure that account is an active DSCC staff user holding the ``super_admin`` role
  with no end date and all-zone scope. It runs after every ``migrate`` (so on every deploy and
  ``make up``) and from ``seed_super_admin``; the account cannot be disabled and its role cannot be
  ended from the API (``SUPER_ADMIN_PROTECTED``).
* **Everything.** The role holds every active permission with the widest scope. The two things a
  permission cannot give are other organisations' own portals, so the super admin *acts as* one:
  a manufacturer (header ``X-Act-As-Manufacturer``) on ``/fleet/portal/`` and
  ``/manufacturing/portal/`` and a citizen (header
  ``X-Act-As-Citizen``) on ``/citizen/``. Only the super admin can do it; each use is audited
  (every change, and a read once per ten minutes per target).
"""

from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from apps.core import audit
from apps.core.enums import AuditAction

from . import access
from .enums import OrganisationKind, UserType
from .models import Role, User, UserRole, organisation_of_kind

SUPER_ADMIN_ROLE = "super_admin"
HEADER_CITIZEN = "X-Act-As-Citizen"
HEADER_MANUFACTURER = "X-Act-As-Manufacturer"
_SAFE = ("GET", "HEAD", "OPTIONS")


def designated_email() -> str:
    return str(getattr(settings, "SUPER_ADMIN_EMAIL", "") or "").strip().lower()


def is_designated(user: Any) -> bool:
    email = designated_email()
    return bool(email) and str(getattr(user, "email", "")).strip().lower() == email


def _active_today() -> Q:
    today = timezone.localdate()
    return (Q(valid_from__isnull=True) | Q(valid_from__lte=today)) & (
        Q(valid_to__isnull=True) | Q(valid_to__gte=today)
    )


def ensure() -> str:
    """Repair the designated account in the database. Returns what was done: ``"missing"`` (no such
    user yet: ``seed_super_admin`` creates it when a password is given), ``"ok"`` or ``"repaired"``.
    Keycloak is not touched here."""
    email = designated_email()
    user = User.objects.filter(email__iexact=email).first() if email else None
    role = Role.objects.filter(code=SUPER_ADMIN_ROLE).first()
    if user is None or role is None:
        return "missing"
    changed: list[str] = []
    if user.user_type != UserType.STAFF:
        return "missing"  # a citizen account with that address is never promoted
    if not user.is_active:
        user.is_active = True
        changed.append("active")
    if not (user.is_staff and user.is_superuser):
        user.is_staff = user.is_superuser = True
        changed.append("flags")
    org = user.organisation
    if org is None or org.kind != OrganisationKind.DSCC:
        user.organisation = organisation_of_kind(OrganisationKind.DSCC)
        changed.append("organisation")
    if changed:
        user.save()
    holds = UserRole.objects.filter(user=user, role=role).filter(_active_today()).exists()
    if not holds:
        grant = UserRole.objects.filter(user=user, role=role).first()
        if grant is None:
            grant = UserRole(user=user, role=role)
        grant.scope_type, grant.scope_ids = "ALL", []
        grant.valid_from = grant.valid_to = None
        grant.save()
        changed.append("role")
    if not changed:
        return "ok"
    access.bump_user_version(user.pk)
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="iam.user",
        entity_id=user.pk,
        after={"super_admin": "repaired", "fixed": changed},
        actor_type="SYSTEM",
    )
    return "repaired"


# ------------------------------------------------------------------ acting as another portal


def requested(request: Any, header: str) -> str:
    return str(request.headers.get(header, "")).strip()


def audit_act_as(actor: User, request: Any, *, kind: str, target_id: Any) -> None:
    """Every change made while acting as someone else is audited; a read once per ten minutes."""
    if request.method in _SAFE and not cache.add(f"act-as:{actor.pk}:{kind}:{target_id}", 1, 600):
        return
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE if request.method not in _SAFE else AuditAction.VIEW_SENSITIVE,
        entity=f"iam.act_as_{kind}",
        entity_id=str(target_id),
        after={"method": request.method, "path": request.path[:200]},
        request=request,
    )
