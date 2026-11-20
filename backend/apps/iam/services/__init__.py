"""Write paths for identity: token linking, citizen signup, preferences, login events."""

import hashlib
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit
from apps.core.enums import AuditAction

from .. import keycloak_admin
from ..enums import Language, LoginResult, LoginSource, Theme, UserType
from ..exceptions import (
    AccountDisabled,
    AccountNotProvisioned,
    AccountTypeMismatch,
    ServiceUnavailable,
)
from ..keycloak_admin import KeycloakAdminError
from ..models import LoginEvent, User

logger = logging.getLogger(__name__)


def _user_type_for_client(azp: str) -> str:
    return UserType.CITIZEN if azp == settings.KEYCLOAK_CITIZEN_CLIENT_ID else UserType.STAFF


def _check_account(user: User, azp: str) -> None:
    if not user.is_active:
        raise AccountDisabled()
    if user.user_type != _user_type_for_client(azp):
        # e.g. a staff SSO session reused by the citizen client (or the reverse)
        raise AccountTypeMismatch()


def _audit_denied(sub: str, user: User | None, reason: str) -> None:
    """Audit a refused sign-in, at most once per account and reason per 10 minutes (a disabled
    user hammering the API must not flood the log). Identifies the account by Keycloak id."""
    if not cache.add(f"iam:denied-audit:{sub}:{reason}", 1, 600):
        return
    audit.record(
        actor=user,
        action=AuditAction.LOGIN,
        entity="iam.user",
        entity_id=user.pk if user else sub,
        after={"result": "DENIED", "reason": reason},
    )


def resolve_user_from_claims(claims: dict[str, Any]) -> User:
    """Link a verified token to an `iam.User` (by sub, then email, then auto-provision).

    The account type is derived from the client (`azp`), never trusted from the user row alone.
    """
    sub = str(claims["sub"])
    azp = str(claims["azp"])
    email = str(claims.get("email", "")).strip().lower()
    email_verified = bool(claims.get("email_verified", False))
    name = str(claims.get("name", "")).strip()
    wanted_type = _user_type_for_client(azp)

    user = User.objects.filter(keycloak_sub=sub).first()
    if user is None and email:
        candidate = User.objects.filter(email__iexact=email, keycloak_sub__isnull=True).first()
        # Link a pre-created account by email: only when Keycloak vouches for the address, or when a
        # citizen proved ownership through the emailed code (the citizen flow IS the verification).
        if candidate is not None and (
            email_verified
            or (wanted_type == UserType.CITIZEN and candidate.user_type == UserType.CITIZEN)
        ):
            candidate.keycloak_sub = sub
            candidate.save(update_fields=["keycloak_sub", "updated_at"])
            user = candidate
            audit.record(
                actor=user,
                action=AuditAction.UPDATE,
                entity="iam.user",
                entity_id=user.pk,
                after={"action": "link_keycloak", "client": azp},
            )
    if user is None:
        if wanted_type == UserType.CITIZEN or settings.KEYCLOAK_AUTOPROVISION_STAFF:
            user = _provision(sub=sub, email=email, name=name, user_type=wanted_type)
        else:
            _audit_denied(sub, None, "account_not_provisioned")
            raise AccountNotProvisioned()

    try:
        _check_account(user, azp)
    except (AccountDisabled, AccountTypeMismatch) as exc:
        _audit_denied(sub, user, exc.default_code)
        raise

    if not user.full_name_en and name:
        user.full_name_en = name[:150]
    user.last_login = timezone.now()
    user.save(update_fields=["full_name_en", "last_login", "updated_at"])

    if wanted_type == UserType.CITIZEN and not email_verified:
        from ..tasks import mark_citizen_email_verified  # local import: avoids a circular import

        mark_citizen_email_verified.delay(sub)
    return user


def _provision(*, sub: str, email: str, name: str, user_type: str) -> User:
    if not email:
        raise AccountNotProvisioned()
    try:
        with transaction.atomic():
            user = User(
                keycloak_sub=sub,
                email=email,
                user_type=user_type,
                full_name_en=name[:150],
            )
            user.set_unusable_password()
            user.save()
            audit.record(
                actor=user,
                action=AuditAction.CREATE,
                entity="iam.user",
                entity_id=user.pk,
                after={"action": "auto_provision", "user_type": user_type},
            )
            return user
    except IntegrityError:
        # concurrent first requests: the other one created it
        existing = User.objects.filter(keycloak_sub=sub).first()
        if existing is None:
            raise
        return existing


def update_preferences(*, user: User, language: str | None, theme: str | None) -> User:
    fields = ["updated_at"]
    if language is not None:
        user.preferred_language = Language(language)
        fields.append("preferred_language")
    if theme is not None:
        user.preferred_theme = Theme(theme)
        fields.append("preferred_theme")
    user.save(update_fields=fields)
    return user


def signup_citizen(*, email: str, full_name_bn: str, full_name_en: str = "") -> None:
    """Create (or find) the Keycloak and Django citizen records. Idempotent and silent about
    whether the account already existed (the caller always answers 202).

    Keycloak is the source of the identity; the emailed code at login proves mailbox ownership.
    """
    email = email.strip().lower()
    try:
        kc_user = keycloak_admin.find_user_by_email(email)
        if kc_user is None:
            kc_id = keycloak_admin.create_user(
                email=email,
                first_name=full_name_en or full_name_bn,
                email_verified=False,
            )
        else:
            kc_id = str(kc_user["id"])
    except KeycloakAdminError as exc:
        logger.warning("citizen signup: Keycloak unavailable")
        raise ServiceUnavailable() from exc

    with transaction.atomic():
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            try:
                user = User(
                    email=email,
                    keycloak_sub=kc_id,
                    user_type=UserType.CITIZEN,
                    full_name_bn=full_name_bn[:150],
                    full_name_en=full_name_en[:150],
                )
                user.set_unusable_password()
                user.save()
            except IntegrityError:
                return  # a concurrent signup created it
        # Existing rows (incl. staff addresses) are left untouched: no overwrite, no info leak.


# ---------------------------------------------------------------- login events

_RESULT_BY_TYPE = {
    "LOGIN": LoginResult.SUCCESS,
    "LOGIN_ERROR": LoginResult.FAILURE,
    "USER_DISABLED_BY_TEMPORARY_LOCKOUT": LoginResult.LOCKED,
    "USER_DISABLED_BY_PERMANENT_LOCKOUT": LoginResult.LOCKED,
}
_LOCK_ERRORS = {"user_temporarily_disabled", "user_disabled"}
SYNC_TYPES = list(_RESULT_BY_TYPE)


def event_fingerprint(event: dict[str, Any]) -> str:
    """Stable id for a Keycloak event (events have no id of their own)."""
    key = json.dumps(
        [
            event.get("time"),
            event.get("type"),
            event.get("userId"),
            event.get("clientId"),
            event.get("ipAddress"),
            sorted((event.get("details") or {}).items()),
        ],
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(key.encode()).hexdigest()


def sync_login_events(*, now: datetime | None = None) -> int:
    """Pull new Keycloak login events into `iam_login_event`; returns how many rows were added."""
    now = now or timezone.now()
    last = LoginEvent.objects.filter(source=LoginSource.KEYCLOAK_EVENT).order_by("-at").first()
    since = (last.at - timedelta(minutes=2)) if last else now - timedelta(days=1)
    events = keycloak_admin.list_events(types=SYNC_TYPES, date_from=since.date().isoformat())

    users_by_sub = dict(
        User.objects.filter(keycloak_sub__isnull=False).values_list("keycloak_sub", "id")
    )
    rows: list[LoginEvent] = []
    for ev in events:
        at = datetime.fromtimestamp(int(ev["time"]) / 1000, tz=UTC)
        if at < since:
            continue
        etype = ev.get("type", "")
        result = _RESULT_BY_TYPE.get(etype)
        if result is None:
            continue
        if etype == "LOGIN_ERROR" and (ev.get("error") in _LOCK_ERRORS):
            result = LoginResult.LOCKED
        rows.append(
            LoginEvent(
                user_id=users_by_sub.get(ev.get("userId") or ""),
                at=at,
                ip=ev.get("ipAddress") or None,
                result=result,
                source=LoginSource.KEYCLOAK_EVENT,
                kc_event_id=event_fingerprint(ev),
            )
        )
    before = LoginEvent.objects.count()
    LoginEvent.objects.bulk_create(rows, ignore_conflicts=True)
    return LoginEvent.objects.count() - before
