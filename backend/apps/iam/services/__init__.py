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
    WrongAppRole,
)
from ..models import LoginEvent, User

logger = logging.getLogger(__name__)


def _user_type_for_client(azp: str) -> str:
    citizen_clients = (
        settings.KEYCLOAK_CITIZEN_CLIENT_ID,
        settings.KEYCLOAK_CITIZEN_MOBILE_CLIENT_ID,
    )
    return UserType.CITIZEN if azp in citizen_clients else UserType.STAFF


def _is_app_client(azp: str) -> bool:
    return azp in (
        settings.KEYCLOAK_MOBILE_CLIENT_ID,
        settings.KEYCLOAK_CITIZEN_MOBILE_CLIENT_ID,
    )


def _check_account(user: User, azp: str) -> None:
    if not user.is_active:
        raise AccountDisabled()
    if user.user_type != _user_type_for_client(azp):
        if _is_app_client(azp):  # the app: no exceptions, and it explains the other choice
            raise WrongAppRole()
        if azp == settings.KEYCLOAK_CITIZEN_CLIENT_ID and user.user_type == UserType.STAFF:
            from apps.iam.selectors import is_super_admin

            if is_super_admin(user):  # the super admin enters every portal (ADR-W-025)
                return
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


def update_preferences(
    *, user: User, language: str | None, theme: str | None, ui_style: str | None = None
) -> User:
    """Save what is given (``None`` leaves a value as it is). ``ui_style=""`` goes back to the
    default style (X12.1)."""
    # imported here: authentication loads this module while rest_framework is still starting
    from apps.core import appearance
    from apps.core.exceptions import BusinessRuleError

    wanted: dict[str, str] = {}
    if language is not None:
        wanted["preferred_language"] = Language(language)
    if theme is not None:
        wanted["preferred_theme"] = Theme(theme)
    if ui_style is not None:
        if ui_style:
            offered = appearance.public()
            if not offered["user_switch"] or ui_style not in offered["enabled"]:
                raise BusinessRuleError.from_code("UI_STYLE_NOT_AVAILABLE")
        wanted["ui_style"] = ui_style
    changed = {k: v for k, v in wanted.items() if getattr(user, k) != v}
    if not changed:
        return user
    with transaction.atomic():
        before = {k: getattr(user, k) for k in changed}
        for name, value in changed.items():
            setattr(user, name, value)
        user.save(update_fields=[*changed, "updated_at"])
        audit.record(
            actor=user,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=user.pk,
            before=before,
            after=changed,
        )
    return user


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
