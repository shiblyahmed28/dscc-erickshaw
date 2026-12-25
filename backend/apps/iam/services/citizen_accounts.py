"""Citizen accounts (W2.1, ADR-W-016): sign up with a mobile number or an email, confirm with a
one-time code, set a password, reset it by code, add the second contact, and the account the
counter makes for an applicant. Django keeps the account; the password lives only in Keycloak.

Public entry points never say whether a contact already has an account (neutral answers), except
at the last step where the person holds the code for that contact."""

import logging
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog

from .. import contact, keycloak_admin, otp
from ..enums import OtpChannel, OtpPurpose, UserType
from ..exceptions import ServiceUnavailable
from ..keycloak_admin import KeycloakAdminError
from ..models import Otp, User
from ._common import validate_password

logger = logging.getLogger(__name__)


def _classify(raw: str) -> tuple[str, str]:
    try:
        return contact.classify(raw)
    except contact.ContactError as exc:
        raise BusinessRuleError.from_code(exc.code) from None


def _classify_in(raw: str, wanted: str | None) -> tuple[str, str]:
    """The contact's own channel, or the one the person chose (X8.2).

    The choice is honoured only when the contact can take it: a mobile number asked for by e-mail
    is refused, and an address asked for by SMS is refused too. Without a choice the contact
    decides, as it always did.
    """
    channel, target = _classify(raw)
    if not wanted or wanted == channel:
        return channel, target
    if wanted == OtpChannel.SMS:
        try:
            return OtpChannel.SMS, contact.normalise_mobile(raw)
        except contact.ContactError as exc:
            raise BusinessRuleError.from_code(exc.code) from None
    try:
        return OtpChannel.EMAIL, contact.normalise_email(raw)
    except contact.ContactError as exc:
        raise BusinessRuleError.from_code(exc.code) from None


def find_citizen(channel: str, target: str) -> User | None:
    """The citizen account that has this contact (email or mobile)."""
    base = User.objects.filter(user_type=UserType.CITIZEN)
    if channel == OtpChannel.EMAIL:
        return base.filter(email__iexact=target).first()
    return base.filter(phone=target).first()


def _kc(call: Any, /, *args: Any, **kwargs: Any) -> Any:
    try:
        return call(*args, **kwargs)
    except KeycloakAdminError as exc:
        logger.warning("citizen account: keycloak %s failed (%s)", call.__name__, exc.status)
        raise ServiceUnavailable() from exc


# ------------------------------------------------------------------ sign-up and reset


def code_rules() -> dict[str, Any]:
    """What a sign-up form tells the person before they type (M3.1): from the settings."""
    bn, en = _pair("PASSWORD_POLICY")
    return {
        "code_length": settings.OTP_LENGTH,
        "resend_seconds": settings.OTP_RESEND_SECONDS,
        "valid_minutes": settings.OTP_TTL_MINUTES,
        "password_rule_bn": bn,
        "password_rule_en": en,
    }


def request_code(
    *,
    purpose: str,
    raw_contact: str,
    ip: str | None,
    lang: str = "bn",
    channel: str | None = None,
) -> str:
    """Send a sign-up or reset code. Returns the contact as typed (normalised). Same answer
    whether or not an account exists: a code goes out only when it makes sense, and the limits
    count either way.

    X8.2: ``channel`` says where the code should go (SMS or e-mail); without it the contact
    decides.
    """
    if purpose not in (OtpPurpose.SIGNUP, OtpPurpose.RESET):
        raise BusinessRuleError.from_code("validation")
    chosen, target = _classify_in(raw_contact, channel)
    if chosen == OtpChannel.SMS:
        from apps.notify import sms  # local: notify reads iam models

        if not sms.enabled():
            # X10.7: with SMS switched off no code would ever arrive, so say it. The answer is
            # the same for every number, so it tells nothing about an account (rule 19).
            raise BusinessRuleError.from_code("OTP_SMS_OFF")
    existing = find_citizen(chosen, target)
    send = existing is None if purpose == OtpPurpose.SIGNUP else existing is not None
    row = otp.issue(
        purpose=purpose,
        channel=chosen,
        target=target,
        ip=ip,
        user=existing if purpose == OtpPurpose.RESET else None,
        send=send,
        lang=lang,
    )
    return row.target_hint


def complete_signup(
    *,
    raw_contact: str,
    code: str,
    password: str,
    full_name_bn: str,
    full_name_en: str = "",
    request: Any = None,
    channel: str | None = None,
) -> User:
    """Check the code, then create the Keycloak user (with the password) and the Django account."""
    channel, target = _classify_in(raw_contact, channel)
    validate_password(password, target.split("@")[0] if channel == OtpChannel.EMAIL else target)
    otp.verify(purpose=OtpPurpose.SIGNUP, channel=channel, target=target, code=code)
    if find_citizen(channel, target) is not None or (
        channel == OtpChannel.EMAIL and User.objects.filter(email__iexact=target).exists()
    ):
        raise BusinessRuleError("ACCOUNT_EXISTS", *_pair("ACCOUNT_EXISTS"), status=409)
    is_email = channel == OtpChannel.EMAIL
    try:
        kc_id = keycloak_admin.create_user(
            username=target if is_email else contact.local_mobile(target),
            email=target if is_email else "",
            first_name=full_name_en or full_name_bn,
            email_verified=is_email,
            password=password,
        )
    except KeycloakAdminError as exc:
        if exc.status == 409:  # a Keycloak user with this name exists already (legacy account)
            raise BusinessRuleError("ACCOUNT_EXISTS", *_pair("ACCOUNT_EXISTS"), status=409) from exc
        logger.warning("citizen signup: keycloak create failed (%s)", exc.status)
        raise ServiceUnavailable() from exc
    try:
        _kc(keycloak_admin.mark_citizen, kc_id)  # ADR-W-033: password only, no authenticator
        with transaction.atomic():
            user = User(
                keycloak_sub=kc_id,
                user_type=UserType.CITIZEN,
                email=target if is_email else contact.placeholder_email(target),
                phone="" if is_email else target,
                full_name_bn=full_name_bn[:150],
                full_name_en=full_name_en[:150],
            )
            user.set_unusable_password()
            user.save()
            audit.record(
                actor=user,
                action=AuditAction.CREATE,
                entity="iam.user",
                entity_id=user.pk,
                after={
                    "action": "citizen_signup",
                    "channel": channel,
                    "contact": otp_hint(channel, target),
                },
                request=request,
            )
    except IntegrityError:
        _undo_keycloak(kc_id)
        raise BusinessRuleError("ACCOUNT_EXISTS", *_pair("ACCOUNT_EXISTS"), status=409) from None
    except Exception:
        _undo_keycloak(kc_id)
        raise
    return user


def otp_hint(channel: str, target: str) -> str:
    """The contact a code went to, in full (ADR-X01): it is what the person typed, and staff see
    it in the audit log."""
    return target


def _pair(code: str) -> tuple[str, str]:
    from apps.core.messages import message_pair

    return message_pair(code)


def _undo_keycloak(kc_id: str) -> None:
    try:
        keycloak_admin.delete_user(kc_id)
    except KeycloakAdminError:
        logger.warning("citizen signup: could not remove the half-made Keycloak user")


def reset_password(
    *,
    raw_contact: str,
    code: str,
    password: str,
    request: Any = None,
    channel: str | None = None,
) -> User:
    """Set a new password after a reset code; every open session is ended."""
    channel, target = _classify_in(raw_contact, channel)
    validate_password(password, target.split("@")[0] if channel == OtpChannel.EMAIL else target)
    otp.verify(purpose=OtpPurpose.RESET, channel=channel, target=target, code=code)
    user = find_citizen(channel, target)
    if user is None or not user.is_active or not user.keycloak_sub:
        raise BusinessRuleError.from_code("OTP_INVALID")
    _kc(keycloak_admin.reset_password, user.keycloak_sub, password, temporary=False)
    _kc(keycloak_admin.logout_user, user.keycloak_sub)
    audit.record(
        actor=user,
        action=AuditAction.UPDATE,
        entity="iam.user",
        entity_id=user.pk,
        after={"action": "password_reset", "channel": channel},
        request=request,
    )
    return user


def set_password_with_link(*, token: str, password: str, request: Any = None) -> User:
    """The one-time link of a counter-made account: choose the first password."""
    row = otp.redeem_set_password_link(token)
    user = row.user
    assert user is not None  # noqa: S101 (redeem refuses rows without a user)
    if not user.is_active:
        raise BusinessRuleError.from_code("SET_PASSWORD_LINK_INVALID")
    validate_password(password, user.email.split("@")[0])
    if not user.keycloak_sub:
        raise BusinessRuleError.from_code("SET_PASSWORD_LINK_INVALID")
    _kc(keycloak_admin.reset_password, user.keycloak_sub, password, temporary=False)
    audit.record(
        actor=user,
        action=AuditAction.UPDATE,
        entity="iam.user",
        entity_id=user.pk,
        after={"action": "password_set_from_link"},
        request=request,
    )
    return user


# ------------------------------------------------------------------ the second contact


def request_add_contact(*, user: User, raw_contact: str, ip: str | None, lang: str = "bn") -> str:
    """Send a code to a new contact (the kind the account lacks). A contact that belongs to another
    account gets no code and the same answer."""
    channel, target = _classify(raw_contact)
    _assert_slot_free(user, channel)
    taken = (
        User.objects.filter(
            Q(email__iexact=target) if channel == OtpChannel.EMAIL else Q(phone=target)
        )
        .exclude(pk=user.pk)
        .exists()
    )
    row = otp.issue(
        purpose=OtpPurpose.ADD_CONTACT,
        channel=channel,
        target=target,
        ip=ip,
        user=user,
        send=not taken,
        lang=lang,
    )
    return row.target_hint


def _assert_slot_free(user: User, channel: str) -> None:
    has_email = contact.has_real_email(user.email)
    if (channel == OtpChannel.EMAIL and has_email) or (channel == OtpChannel.SMS and user.phone):
        raise BusinessRuleError.from_code("CONTACT_ALREADY_SET")


def confirm_add_contact(*, user: User, raw_contact: str, code: str, request: Any = None) -> User:
    channel, target = _classify(raw_contact)
    _assert_slot_free(user, channel)
    row = otp.verify(purpose=OtpPurpose.ADD_CONTACT, channel=channel, target=target, code=code)
    if row.user_id != user.pk:
        raise BusinessRuleError.from_code("OTP_INVALID")
    if channel == OtpChannel.EMAIL and user.keycloak_sub:
        # Keycloak first: if it refuses, nothing changed here and the person can try again
        _kc(keycloak_admin.set_email, user.keycloak_sub, target)
    try:
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            if channel == OtpChannel.EMAIL:
                locked.email = target
                fields = ["email", "updated_at"]
            else:
                locked.phone = target
                fields = ["phone", "updated_at"]
            locked.save(update_fields=fields)
            audit.record(
                actor=locked,
                action=AuditAction.UPDATE,
                entity="iam.user",
                entity_id=locked.pk,
                after={"action": "add_contact", "channel": channel},
                request=request,
            )
    except IntegrityError:
        raise BusinessRuleError.from_code("OTP_INVALID") from None
    user.refresh_from_db()
    return user


# ------------------------------------------------------------------ counter accounts


def _usable(raw: str, parse: Any) -> str | None:
    try:
        return str(parse(raw)) if raw else None
    except contact.ContactError:
        return None


def ensure_counter_account(*, actor: User | None, person: Any, request: Any = None) -> User | None:
    """The account for a person whose application was filed at the counter: made from the NID's
    person and the mobile number or email on file, with no code. The citizen is told by SMS or
    email and gets a one-time link (24 hours) to choose a password.

    Reuse, not takeover: a person who already has an account gets nothing new; a contact that
    belongs to another account is left alone (a typo at the counter must not hand someone's
    vehicles to a stranger). Returns the new account, or ``None`` when nothing was created."""
    existing = User.objects.filter(person=person).first()
    if existing is not None:
        # a retry after the account was made but the link could not be sent
        if (
            _is_counter_account(existing)
            and not Otp.objects.filter(user=existing, purpose=OtpPurpose.SET_PASSWORD).exists()
        ):
            _send_link(existing)
        return None
    mobile = _usable(person.mobile, contact.normalise_mobile)
    email = _usable(person.email, contact.normalise_email)
    if mobile is None and email is None:
        return None
    if (mobile and User.objects.filter(phone=mobile).exists()) or (
        email and User.objects.filter(email__iexact=email).exists()
    ):
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="person.person",
            entity_id=person.pk,
            after={"action": "counter_account_skipped", "reason": "contact_in_use"},
            request=request,
        )
        return None
    username = contact.local_mobile(mobile) if mobile else (email or "")
    try:
        kc_id = keycloak_admin.create_user(
            username=username,
            email=email or "",
            first_name=person.name_en or person.name_bn,
            email_verified=False,
        )
    except KeycloakAdminError as exc:
        if exc.status != 409:
            logger.warning("counter account: keycloak create failed (%s)", exc.status)
            raise ServiceUnavailable() from exc
        orphan = _call_or_none(keycloak_admin.find_user_by_username, username)
        orphan_id = str(orphan["id"]) if orphan else ""
        if not orphan_id or User.objects.filter(keycloak_sub=orphan_id).exists():
            return None  # a real account holds this name: nothing to take over
        if _kc(keycloak_admin.looks_like_staff_login, orphan_id):
            return None  # a staff login with no Django row yet: never taken over
        kc_id = orphan_id  # a Keycloak user left behind by an earlier half-made account
    try:
        _kc(keycloak_admin.mark_citizen, kc_id)
        with transaction.atomic():
            user = User(
                keycloak_sub=kc_id,
                user_type=UserType.CITIZEN,
                email=email or contact.placeholder_email(mobile or ""),
                phone=mobile or "",
                full_name_bn=person.name_bn[:150],
                full_name_en=(person.name_en or "")[:150],
                person=person,
                # the contact is what the officer typed, not proven: the NID link stays unverified
                # until an officer checks the NID copy (as for every citizen link)
                person_link_verified=False,
            )
            user.set_unusable_password()
            user.save()
            audit.record(
                actor=actor,
                action=AuditAction.CREATE,
                entity="iam.user",
                entity_id=user.pk,
                after={"action": "counter_account", "person_id": str(person.pk)},
                request=request,
            )
    except IntegrityError:
        _undo_keycloak(kc_id)
        return None
    except Exception:
        _undo_keycloak(kc_id)
        raise
    _send_link(user)
    return user


def _is_counter_account(user: User) -> bool:
    return AuditLog.objects.filter(
        entity="iam.user", entity_id=str(user.pk), after__action="counter_account"
    ).exists()


def _call_or_none(call: Any, /, *args: Any) -> Any:
    try:
        return call(*args)
    except KeycloakAdminError:
        return None


def _send_link(user: User) -> None:
    """The one-time set-password link, by SMS to the mobile (else by email)."""
    if user.phone:
        otp.issue_set_password_link(user=user, channel=OtpChannel.SMS, target=user.phone)
    elif contact.has_real_email(user.email):
        otp.issue_set_password_link(user=user, channel=OtpChannel.EMAIL, target=user.email)


# ------------------------------------------------------------------ officer relink


def relink_person(
    *, actor: User, user: User, person: Any, reason: str, request: Any = None
) -> User:
    """An officer moves a citizen account to another person (wrong NID at set-up), with a reason.
    The old link is written to the audit trail; the person must not belong to another account."""
    if not reason.strip():
        raise BusinessRuleError.from_code("RELINK_REASON_REQUIRED")
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk, user_type=UserType.CITIZEN)
        if User.objects.filter(person=person).exclude(pk=locked.pk).exists():
            raise BusinessRuleError.from_code("RELINK_TARGET_TAKEN")
        before = {"person_id": str(locked.person_id) if locked.person_id else None}
        locked.person = person
        locked.person_link_verified = True
        locked.save(update_fields=["person", "person_link_verified", "updated_at"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=locked.pk,
            before=before,
            after={"person_id": str(person.pk), "relink_reason": reason.strip()[:300]},
            request=request,
        )
    if locked.keycloak_sub:  # the account now shows another person's data: sign it out everywhere
        _call_or_none(keycloak_admin.logout_user, locked.keycloak_sub)
    return locked
