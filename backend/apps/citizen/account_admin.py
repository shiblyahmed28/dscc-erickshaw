"""Citizen account management, officer side (X9.3, ADR-X78).

An officer finds the accounts made at ``/citizen/`` (sign-up or counter) and, with the right
permission, changes them. The rules every function here follows:

* **Keycloak and the database never differ.** Keycloak holds the username, the e-mail, the password
  and ``enabled``; Django mirrors the e-mail and the mobile. A change calls Keycloak **first**: if
  it refuses nothing changed here; if the database then fails, the Keycloak change is put back.
* **Citizens only.** Every lookup is ``user_type = CITIZEN``; a staff account is a 404 here.
* **Every write is audited** (old → new) and counted against the officer's hourly limit
  (``CITIZEN_ACCOUNT_CHANGES_PER_HOUR``).
* **Secrets stay hidden.** The one-time temporary password is returned to the caller once and is
  never stored, logged, audited or sent.

The services live in the ``citizen`` app, not in ``iam``, because they also change the linked
person record (``iam`` never imports ``person``).
"""

import logging
import re
import secrets
import string
import threading
from collections.abc import Callable
from datetime import date
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound

from apps.core import audit, city, events, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.iam import contact, keycloak_admin, otp
from apps.iam.enums import OtpChannel, UserType
from apps.iam.exceptions import ServiceUnavailable
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import User
from apps.iam.services import citizen_accounts
from apps.iam.services._common import PASSWORD_MIN, validate_password
from apps.person import services as person_services
from apps.person.enums import NidVerifyStatus
from apps.person.models import Person

logger = logging.getLogger(__name__)

SETTING_LIMIT = "CITIZEN_ACCOUNT_CHANGES_PER_HOUR"
_NID_VERIFIED = (NidVerifyStatus.MANUAL_VERIFIED, NidVerifyStatus.API_VERIFIED)


# ------------------------------------------------------------------ guards


def get_account(user_id: Any) -> User:
    """The citizen account, or a 404: a staff account never appears on this page."""
    user = (
        User.objects.select_related("person").filter(pk=user_id, user_type=UserType.CITIZEN).first()
    )
    if user is None:
        raise NotFound()
    return user


def _spend_change(actor: User) -> None:
    """Count one change against the officer's hour (``CITIZEN_ACCOUNT_CHANGES_PER_HOUR``)."""
    limit = int(settings_store.get_value(SETTING_LIMIT))
    bucket = timezone.now().strftime("%Y%m%d%H")
    key = f"citizen-account-changes:{actor.pk}:{bucket}"
    cache.add(key, 0, timeout=3600)
    try:
        used = cache.incr(key)
    except ValueError:  # the key expired between the two calls
        cache.add(key, 1, timeout=3600)
        used = 1
    if used > limit:
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_RATE_LIMIT", limit=limit, status=429)


def _reason(text: str) -> str:
    reason = str(text or "").strip()
    if not reason:
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_REASON_REQUIRED")
    return reason[:300]


def _login_id(user: User) -> str:
    if not user.keycloak_sub:
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_NO_LOGIN")
    return user.keycloak_sub


def _kc(call: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Any:
    try:
        return call(*args, **kwargs)
    except KeycloakAdminError as exc:
        logger.warning("citizen account admin: keycloak %s failed (%s)", call.__name__, exc.status)
        raise ServiceUnavailable() from exc


def _undo(call: Callable[..., Any], /, *args: Any, **kwargs: Any) -> None:
    """Put a Keycloak change back after the database refused. Never raises: the original error is
    the one the officer must see, and a failed undo is logged for the administrator."""
    try:
        call(*args, **kwargs)
    except KeycloakAdminError:
        logger.error(
            "citizen account admin: could not undo %s; Keycloak and the database differ",
            call.__name__,
        )
        sub = str(args[0]) if args else ""
        if transaction.get_connection().in_atomic_block:
            _PENDING.items.append((sub, call.__name__))  # written once the transaction has ended
        else:
            _audit_failed_undo(sub, call.__name__)


class _Pending(threading.local):
    items: list[tuple[str, str]]

    def __init__(self) -> None:
        self.items = []


_PENDING = _Pending()


def _audit_failed_undo(sub: str, call_name: str) -> None:
    """The one case where Keycloak and the database differ: leave a row the administrator sees."""
    user = User.objects.filter(keycloak_sub=sub).first()
    try:
        audit.record(
            actor=None,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=user.pk if user else sub,
            after={"action": "citizen_account_undo_failed", "call": call_name},
        )
    except Exception:  # never hide the officer's real error behind an audit failure
        logger.exception("citizen account admin: could not record a failed undo")


def _officer_name(actor: User) -> str:
    return actor.full_name_en or actor.full_name_bn or actor.email


# ------------------------------------------------------------------ the sign-in data, read live


def keycloak_state(user: User) -> dict[str, Any]:
    """What Keycloak says about the account (username, e-mail verified, enabled); ``available`` is
    False when it cannot be reached, so the page still opens."""
    if not user.keycloak_sub:
        return {"available": False, "linked": False}
    try:
        found = keycloak_admin.get_user(user.keycloak_sub)
    except KeycloakAdminError:
        return {"available": False, "linked": True}
    if found is None:
        return {"available": True, "linked": False}
    return {
        "available": True,
        "linked": True,
        "username": found.get("username", ""),
        "email_verified": bool(found.get("emailVerified")),
        "enabled": bool(found.get("enabled", True)),
    }


# ------------------------------------------------------------------ personal details


def _edit_profile(
    *,
    actor: User,
    user: User,
    name_bn: str | None = None,
    name_en: str | None = None,
    present_address: str | None = None,
    date_of_birth: date | None = None,
    request: Any = None,
) -> User:
    """Change the name (account and linked person), the address and the date of birth (person).
    The date of birth cannot change once the NID check gave it. Keycloak's first name follows."""
    person_fields: dict[str, Any] = {}
    account_fields: dict[str, str] = {}
    if name_bn is not None and name_bn.strip():
        account_fields["full_name_bn"] = name_bn.strip()[:150]
        person_fields["name_bn"] = name_bn.strip()[:150]
    if name_en is not None:
        account_fields["full_name_en"] = name_en.strip()[:150]
        person_fields["name_en"] = name_en.strip()[:150]
    if present_address is not None:
        person_fields["present_address"] = present_address.strip()
    if date_of_birth is not None:
        person_fields["date_of_birth"] = date_of_birth
    if not account_fields and not person_fields:
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_NO_CHANGE")
    person = user.person
    if person is None:
        person_fields = {}  # an account without a person has no address or date of birth
        if not account_fields:
            raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_NO_CHANGE")
    elif (
        "date_of_birth" in person_fields
        and person_fields["date_of_birth"] != person.date_of_birth
        and person.nid_verify_status in _NID_VERIFIED
    ):
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_DOB_FROM_NID")
    _spend_change(actor)  # a refused form costs nothing
    old_first = user.full_name_en or user.full_name_bn
    new_first = account_fields.get("full_name_en", user.full_name_en) or account_fields.get(
        "full_name_bn", user.full_name_bn
    )
    kc_changed = bool(user.keycloak_sub) and new_first != old_first
    if kc_changed:
        _kc(keycloak_admin.update_user, _login_id(user), first_name=new_first)
    try:
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            before = {k: getattr(locked, k) for k in account_fields}
            for name, value in account_fields.items():
                setattr(locked, name, value)
            if account_fields:
                locked.save(update_fields=[*account_fields, "updated_at"])
            if person is not None and person_fields:
                person_services.update_person(
                    actor=actor, person=person, request=request, **person_fields
                )
            audit.record(
                actor=actor,
                action=AuditAction.UPDATE,
                entity="iam.user",
                entity_id=locked.pk,
                before=before,
                after={**account_fields, "action": "citizen_edit_profile"},
                request=request,
            )
    except Exception:
        if kc_changed:
            _undo(keycloak_admin.update_user, _login_id(user), first_name=old_first)
        raise
    return get_account(user.pk)


# ------------------------------------------------------------------ the sign-in details


def _normalise(raw: str | None, parse: Callable[[str], str]) -> str | None:
    if raw is None or not str(raw).strip():
        return None
    try:
        return parse(str(raw))
    except contact.ContactError as exc:
        raise BusinessRuleError.from_code(exc.code) from None


def _derived_username(
    kc_username: str,
    *,
    old_phone: str,
    new_phone: str | None,
    old_email: str,
    new_email: str | None,
) -> str | None:
    """The username that follows a changed contact: a citizen who signs in by typing the mobile
    keeps doing so with the new one, and one who signs in with the e-mail likewise."""
    if new_phone and old_phone and kc_username == contact.local_mobile(old_phone):
        return contact.local_mobile(new_phone)
    if new_phone and not old_phone and not contact.has_real_email(old_email):
        return contact.local_mobile(new_phone)
    by_email = contact.has_real_email(old_email) and kc_username.lower() == old_email.lower()
    if new_phone and by_email:
        # the sign-in page asks for "mobile or e-mail" and Keycloak finds an e-mail by itself, so
        # with the mobile as the username both work (B-148: the new mobile did not)
        return contact.local_mobile(new_phone)
    if new_email and by_email:
        return new_email
    return None


def _with_account_lock(inner: Callable[..., Any], *, user: User, **kwargs: Any) -> Any:
    """Run ``inner`` with the account row locked from before its first Keycloak call to the end
    of the database write, so a second officer's overlapping change waits and an undo can never
    overwrite a change committed meanwhile (X9.3 review M1, independent review M1)."""
    _PENDING.items.clear()
    try:
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            return inner(user=locked, **kwargs)
    except Exception:
        failed, _PENDING.items[:] = list(_PENDING.items), []
        for sub, name in failed:
            _audit_failed_undo(sub, name)
        raise


def change_login(*, user: User, **kwargs: Any) -> User:
    return _with_account_lock(_change_login, user=user, **kwargs)


def edit_profile(*, user: User, **kwargs: Any) -> User:
    return _with_account_lock(_edit_profile, user=user, **kwargs)


def _set_active(*, user: User, **kwargs: Any) -> User:
    return _with_account_lock(_set_active_locked, user=user, **kwargs)


def _change_login(
    *,
    actor: User,
    user: User,
    mobile: str | None = None,
    email: str | None = None,
    username: str | None = None,
    reason: str,
    request: Any = None,
) -> User:
    """Change the mobile, the e-mail or the username a citizen signs in with.

    The new contact is marked **verified by the officer** (Keycloak's e-mail-verified mark; the
    officer's name goes to the audit row) and the old contact is told. Uniqueness is checked in
    both systems. The mobile of the linked person follows when it was the same number."""
    why = _reason(reason)
    new_phone = _normalise(mobile, contact.normalise_mobile)
    new_email = _normalise(email, contact.normalise_email)
    new_username = (username or "").strip().lower() or None
    if new_username is not None and not _USERNAME_OK.fullmatch(new_username):
        # a username like another person's mobile or e-mail would shadow their sign-in
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_USERNAME_INVALID", status=400)
    sub = _login_id(user)
    # before the look-ups: "already taken" must not be free to ask again and again
    _spend_change(actor)
    current = _kc(keycloak_admin.get_user, sub)
    if current is None:
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_NO_LOGIN")
    kc_username = str(current.get("username") or "")
    old_phone, old_email = user.phone, user.email

    if new_phone == old_phone:
        new_phone = None
    if new_email is not None and new_email.lower() == old_email.lower():
        new_email = None
    if new_username == kc_username:
        new_username = None
    if not (new_phone or new_email or new_username):
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_NO_CHANGE")

    if (
        new_phone
        and User.objects.filter(user_type=UserType.CITIZEN, phone=new_phone)
        .exclude(pk=user.pk)
        .exists()
    ) or (new_email and User.objects.filter(email__iexact=new_email).exclude(pk=user.pk).exists()):
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_CONTACT_TAKEN", status=409)

    target_username = new_username or _derived_username(
        kc_username,
        old_phone=old_phone,
        new_phone=new_phone,
        old_email=old_email,
        new_email=new_email,
    )
    if target_username and target_username != kc_username:
        holder = _kc(keycloak_admin.find_user_by_username, target_username)
        if holder and str(holder.get("id")) != sub:
            raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_USERNAME_TAKEN", status=409)
    else:
        target_username = None
    if new_email:
        holder = _kc(keycloak_admin.find_user_by_email, new_email)
        if holder and str(holder.get("id")) != sub:
            raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_CONTACT_TAKEN", status=409)

    old_kc_email = str(current.get("email") or "")
    old_verified = bool(current.get("emailVerified"))
    _kc(
        keycloak_admin.update_login,
        sub,
        username=target_username,
        email=new_email,
        email_verified=True if new_email else None,
    )
    if target_username:  # Keycloak may ignore a username change the realm does not allow
        applied = _kc(keycloak_admin.get_user, sub) or {}
        if str(applied.get("username") or "") != target_username:
            _undo(
                keycloak_admin.update_login,
                sub,
                username=kc_username,
                email=old_kc_email if new_email else None,
                email_verified=old_verified if new_email else None,
            )
            raise ServiceUnavailable()

    try:
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            if new_phone:
                locked.phone = new_phone
            if new_email:
                locked.email = new_email
            locked.save(update_fields=["phone", "email", "updated_at"])
            person = locked.person
            if person is not None:
                sync: dict[str, Any] = {}
                if new_phone and person.mobile in ("", old_phone, contact.local_mobile(old_phone)):
                    sync["mobile"] = new_phone
                if new_email and person.email.lower() in ("", old_email.lower()):
                    sync["email"] = new_email
                if sync:
                    person_services.update_person(
                        actor=actor, person=person, request=request, **sync
                    )
            audit.record(
                actor=actor,
                action=AuditAction.UPDATE,
                entity="iam.user",
                entity_id=locked.pk,
                before={"phone": old_phone, "email": old_email, "username": kc_username},
                after={
                    "action": "citizen_change_login",
                    "phone": locked.phone,
                    "email": locked.email,
                    "username": target_username or kc_username,
                    "verified_by_officer": _officer_name(actor),
                    "reason": why,
                },
                request=request,
            )
    except IntegrityError:
        _undo(
            keycloak_admin.update_login,
            sub,
            username=kc_username if target_username else None,
            email=old_kc_email if new_email else None,
            email_verified=old_verified if new_email else None,
        )
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_CONTACT_TAKEN", status=409) from None
    except Exception:
        _undo(
            keycloak_admin.update_login,
            sub,
            username=kc_username if target_username else None,
            email=old_kc_email if new_email else None,
            email_verified=old_verified if new_email else None,
        )
        raise
    fresh = get_account(user.pk)
    changed = [n for n, v in (("mobile", new_phone), ("email", new_email)) if v] or ["username"]
    events.emit(
        "citizen_account.contact_changed",
        payload={"user_id": str(fresh.pk), "changed": ", ".join(changed)},
        actor=actor,
    )
    if new_phone and old_phone:
        _tell_old_contact(OtpChannel.SMS, old_phone, "mobile", fresh)
    if new_email and contact.has_real_email(old_email):
        _tell_old_contact(OtpChannel.EMAIL, old_email, "e-mail", fresh)
    return fresh


def _tell_old_contact(channel: str, target: str, what: str, user: User) -> None:
    """The old contact hears that the sign-in contact was changed (after the commit, so a rolled
    back change tells nobody). No contact, name or link is in the text."""
    short = city.get_city().short_en
    if (user.preferred_language or "bn") == "en":
        text = f"Your login {what} was changed by {short}. Not you? Call {short}."
    else:
        bn_what = "মোবাইল" if what == "mobile" else "ইমেইল"
        text = f"{short} আপনার লগইন {bn_what} বদলেছে। আপনি না হলে {short}-এ যোগাযোগ করুন।"
    lang = user.preferred_language or "bn"

    def send() -> None:
        try:
            if channel == OtpChannel.EMAIL:
                send_mail(
                    subject=f"{short} e-rickshaw",
                    message=text,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[target],
                )
            else:
                from apps.notify import sms

                sms.queue(
                    to_number=target,
                    text=text,
                    event_code="citizen_account.contact_changed",
                    recipient_user=user,
                )
        except Exception:  # a notice that fails must never undo the change
            logger.warning("citizen account admin: the old-contact notice was not sent (%s)", lang)

    transaction.on_commit(send)


# ------------------------------------------------------------------ password


def send_reset_link(*, actor: User, user: User, channel: str, request: Any = None) -> User:
    """Send the one-time set-password link to the citizen's mobile (SMS) or e-mail."""
    if channel == OtpChannel.SMS:
        target = user.phone
    elif channel == OtpChannel.EMAIL:
        target = user.email if contact.has_real_email(user.email) else ""
    else:
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_NO_CHANNEL")
    if not target or not user.is_active:
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_NO_CHANNEL")
    _login_id(user)
    _spend_change(actor)
    with transaction.atomic():
        otp.issue_set_password_link(
            user=user, channel=channel, target=target, lang=user.preferred_language or "bn"
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=user.pk,
            after={"action": "citizen_reset_link", "channel": channel},
            request=request,
        )
        events.emit(
            "citizen_account.password_reset_by_officer",
            payload={"user_id": str(user.pk), "channel": channel},
            actor=actor,
        )
    return user


def _temporary_password() -> str:
    """A random password that meets the policy (length, upper, lower, digit); 16 characters."""
    length = max(PASSWORD_MIN + 4, 16)
    alphabet = string.ascii_letters + string.digits
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(length))
        try:
            validate_password(candidate, "")
        except BusinessRuleError:
            continue
        return candidate


_USERNAME_OK = re.compile(r"(?![0-9+]+$)[a-z0-9_-]{3,64}")


def set_temporary_password(*, actor: User, user: User, request: Any = None) -> str:
    """Set a temporary password the citizen must change at the next sign-in (Keycloak
    ``temporary=true`` makes it an ``UPDATE_PASSWORD`` action). Every open session ends. The value
    is returned **once** and is not stored, logged, audited or sent anywhere."""
    sub = _login_id(user)
    _spend_change(actor)
    password = _temporary_password()
    # the record first, in one transaction with the change: never a changed password without it
    with transaction.atomic():
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=user.pk,
            after={"action": "citizen_temporary_password"},  # never the value
            request=request,
        )
        events.emit(
            "citizen_account.password_set_by_officer",
            payload={"user_id": str(user.pk)},
            actor=actor,
        )
        _kc(keycloak_admin.reset_password, sub, password, temporary=True)
    # the password is already changed: a failed logout must not hide it from the officer
    try:
        keycloak_admin.logout_user(sub)
    except KeycloakAdminError:
        logger.warning("citizen temporary password: sessions could not be ended for %s", user.pk)
    return password


# ------------------------------------------------------------------ lock, sessions, relink


def _set_active_locked(
    *, actor: User, user: User, active: bool, reason: str, request: Any = None
) -> User:
    why = _reason(reason)
    sub = _login_id(user)
    if user.is_active == active:
        raise BusinessRuleError.from_code("CITIZEN_ACCOUNT_NO_CHANGE")
    _spend_change(actor)
    _kc(keycloak_admin.set_enabled, sub, active)
    try:
        if not active:
            _kc(keycloak_admin.logout_user, sub)  # a locked citizen is out of every session
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            locked.is_active = active
            locked.save(update_fields=["is_active", "updated_at"])
            audit.record(
                actor=actor,
                action=AuditAction.UPDATE,
                entity="iam.user",
                entity_id=locked.pk,
                before={"is_active": not active},
                after={
                    "action": "citizen_unlock" if active else "citizen_lock",
                    "is_active": active,
                    "reason": why,
                },
                request=request,
            )
            if active:
                events.emit(
                    "citizen_account.unlocked", payload={"user_id": str(locked.pk)}, actor=actor
                )
            else:
                events.emit(
                    "citizen_account.locked", payload={"user_id": str(locked.pk)}, actor=actor
                )
    except Exception:
        _undo(keycloak_admin.set_enabled, sub, not active)
        raise
    return get_account(user.pk)


def lock(*, actor: User, user: User, reason: str, request: Any = None) -> User:
    return _set_active(actor=actor, user=user, active=False, reason=reason, request=request)


def unlock(*, actor: User, user: User, reason: str, request: Any = None) -> User:
    return _set_active(actor=actor, user=user, active=True, reason=reason, request=request)


def logout_all(*, actor: User, user: User, request: Any = None) -> User:
    """End every open session of the account."""
    sub = _login_id(user)
    _spend_change(actor)
    with transaction.atomic():  # the record and the sign-out together
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=user.pk,
            after={"action": "citizen_logout_all"},
            request=request,
        )
        events.emit(
            "citizen_account.signed_out_by_officer",
            payload={"user_id": str(user.pk)},
            actor=actor,
        )
        _kc(keycloak_admin.logout_user, sub)
    return user


def relink(*, actor: User, user: User, person: Person, reason: str, request: Any = None) -> User:
    """Link the account to another person record (refused when that person already has an
    account); the old link goes to the audit trail and every session ends."""
    _spend_change(actor)
    return citizen_accounts.relink_person(
        actor=actor, user=user, person=person, reason=reason, request=request
    )
