"""The app's own tokens (ADR-RD-01). The access token is a short JWT for the audience ``ride``; the
refresh token is random, kept only as a hash, bound to a device, and new at every use. Nothing
here is ever logged."""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import jwt
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core import audit
from apps.core.enums import AuditAction

from .account_models import RideAccount, RideDevice, RideRefreshToken
from .enums import AccountStatus

ALGORITHM = "HS256"
AUDIENCE = "ride"
ISSUER = "dscc-ride"


class TokenInvalid(Exception):
    """The token is unknown, over, used before, or its account is closed. One answer for all."""


@dataclass(frozen=True)
class Session:
    access_token: str
    expires_in: int
    refresh_token: str


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()  # 256 random bits: no salt needed


def _access(device: RideDevice, family: uuid.UUID) -> str:
    now = timezone.now()
    return jwt.encode(
        {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": str(device.account_id),
            "sid": str(family),
            "iat": now,
            "exp": now + timedelta(seconds=settings.RIDE_ACCESS_TOKEN_SECONDS),
        },
        settings.RIDE_JWT_SIGNING_KEY,
        algorithm=ALGORITHM,
    )


def _new(device: RideDevice, family: uuid.UUID) -> Session:
    token = secrets.token_urlsafe(32)
    RideRefreshToken.objects.create(
        device=device,
        family=family,
        token_hash=_hash(token),
        expires_at=timezone.now() + timedelta(days=settings.RIDE_REFRESH_TOKEN_DAYS),
    )
    return Session(_access(device, family), settings.RIDE_ACCESS_TOKEN_SECONDS, token)


def open_session(device: RideDevice) -> Session:
    """A new sign-in on a device ends the older session of that device."""
    revoke(RideRefreshToken.objects.filter(device=device))
    return _new(device, uuid.uuid4())


def revoke(tokens: Any) -> int:
    return tokens.filter(revoked_at__isnull=True).update(revoked_at=timezone.now())


def revoke_account(account: RideAccount) -> int:
    from . import signals_out

    signals_out.signed_out(account.pk)
    return revoke(RideRefreshToken.objects.filter(device__account=account))


def refresh(token: str, device_id: str) -> Session:
    """The next pair of tokens. A token used a second time means somebody has a copy: the whole
    family ends, and that stays although this call is refused."""
    with transaction.atomic():
        _lock_account_of(token)
        row = (
            RideRefreshToken.objects.select_for_update(of=("self",))
            .select_related("device__account")
            .filter(token_hash=_hash(token))
            .first()
        )
        now = timezone.now()
        good = (
            row is not None
            and row.revoked_at is None
            and row.expires_at > now
            and row.device.device_id == device_id
            and row.device.account.status == AccountStatus.ACTIVE
        )
        if row is not None and good and row.rotated_at is None:
            row.rotated_at = now
            row.save(update_fields=["rotated_at", "updated_at"])
            RideDevice.objects.filter(pk=row.device_id).update(last_seen_at=now)
            RideAccount.objects.filter(pk=row.device.account_id).update(last_seen_at=now)
            return _new(row.device, row.family)
        if row is not None and row.rotated_at is not None and row.revoked_at is None:
            revoke(RideRefreshToken.objects.filter(family=row.family))
            audit.record(
                actor=None,
                action=AuditAction.UPDATE,
                entity="ride.account",
                entity_id=row.device.account_id,
                after={"action": "refresh_reused", "session": str(row.family)},
            )
    raise TokenInvalid


def _lock_account_of(token: str) -> None:
    """The account is always locked first (a refresh, a sign-out, a block, a deletion), so none of
    them can miss a token that another one is just making, and none waits for another in a ring."""
    owner = (
        RideRefreshToken.objects.filter(token_hash=_hash(token))
        .values_list("device__account_id", flat=True)
        .first()
    )
    if owner is not None:
        RideAccount.objects.select_for_update().filter(pk=owner).first()


@transaction.atomic
def close(token: str) -> None:
    """Sign out: the family of this token ends. An unknown token is not an error."""
    _lock_account_of(token)
    row = RideRefreshToken.objects.select_related("device").filter(token_hash=_hash(token)).first()
    if row is not None and revoke(RideRefreshToken.objects.filter(family=row.family)):
        audit.record(
            actor=None,
            action=AuditAction.LOGOUT,
            entity="ride.account",
            entity_id=row.device.account_id,
            after={"session": str(row.family)},
        )


def account_of(token: str) -> RideAccount:
    return session_of(token)[0]


def session_of(token: str) -> tuple[RideAccount, float]:
    """The account of an access token, and when the token ends. Its session must still be
    open, so a block or a sign-out counts at once and not after the token's quarter of an hour."""
    try:
        claims = jwt.decode(
            token,
            settings.RIDE_JWT_SIGNING_KEY,
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": ["exp", "sub", "sid"]},
        )
        family, account_id = uuid.UUID(claims["sid"]), uuid.UUID(claims["sub"])
    except jwt.PyJWTError, ValueError, TypeError, AttributeError:
        raise TokenInvalid from None
    row = (
        RideRefreshToken.objects.select_related("device__account")
        .filter(
            family=family,
            revoked_at__isnull=True,
            device__account_id=account_id,
            device__account__status=AccountStatus.ACTIVE,
        )
        .first()
    )
    if row is None:
        raise TokenInvalid
    return row.device.account, float(claims["exp"])
