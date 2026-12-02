"""Issue, revoke and resolve QR tokens (R2.2)."""

from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit
from apps.core.enums import AuditAction

from . import qr
from .enums import QrTargetType
from .models import QrToken, Registration


def issue_vehicle_token(registration: Registration) -> QrToken:
    """The plate's token (target = the vehicle). Call inside the issuing transaction."""
    return QrToken.objects.create(
        registration=registration,
        target_type=QrTargetType.VEHICLE,
        target_id=registration.vehicle_id,
        token=qr.new_token(),
        issued_at=timezone.now(),
    )


def owner_token(*, actor: Any, person_id: Any) -> QrToken:
    """The card's token for an owner, created on demand and reused while live."""
    with transaction.atomic():
        live = (
            QrToken.objects.select_for_update()
            .filter(target_type=QrTargetType.OWNER, target_id=person_id, revoked_at__isnull=True)
            .first()
        )
        if live is not None:
            return live
        fresh = QrToken.objects.create(
            target_type=QrTargetType.OWNER, target_id=person_id, token=qr.new_token()
        )
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="fleet.qr_token",
            entity_id=fresh.pk,
            after={"target_type": "OWNER", "target_id": str(person_id)},
        )
    return fresh


def target_token(*, actor: Any, target_type: str, target_id: Any) -> QrToken:
    """The live token of any target (X3.1: a licence), created once and reused while live. Call
    inside the transaction that creates the target."""
    with transaction.atomic():
        live = (
            QrToken.objects.select_for_update()
            .filter(target_type=target_type, target_id=target_id, revoked_at__isnull=True)
            .first()
        )
        if live is not None:
            return live
        fresh = QrToken.objects.create(
            target_type=QrTargetType(target_type), target_id=target_id, token=qr.new_token()
        )
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="fleet.qr_token",
            entity_id=fresh.pk,
            after={"target_type": str(target_type), "target_id": str(target_id)},
        )
    return fresh


def live_target_token(target_type: str, target_id: Any) -> QrToken | None:
    return QrToken.objects.filter(
        target_type=target_type, target_id=target_id, revoked_at__isnull=True
    ).first()


def revoke_owner_token(*, actor: Any, person_id: Any, reason: str) -> int:
    """Revoke the owner's live card token (a lost card); ``owner_token`` then issues a new one."""
    return QrToken.objects.filter(
        target_type=QrTargetType.OWNER, target_id=person_id, revoked_at__isnull=True
    ).update(revoked_at=timezone.now(), revoke_reason=reason.strip()[:300])
