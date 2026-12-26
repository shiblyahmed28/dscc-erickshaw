"""Riders of the app (RD1.2): sign-in with a code to the mobile, the profile, the emergency
contacts, and what DSCC may do to an account."""

from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, city
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.iam import otp
from apps.iam.contact import ContactError, normalise_mobile
from apps.iam.enums import OtpChannel, OtpPurpose
from apps.notify import sms

from . import tokens, tries
from .account_models import EmergencyContact, RideAccount, RideDevice
from .enums import AccountStatus

MAX_CONTACTS = 3
CONTACT_SECONDS = 24 * 3600  # one text a day per rider and number, three per number
BANGLA = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
SMS_CHARS = 160  # one paid text of the gateway (ASCII)


def mobile_of(raw: str) -> str:
    try:
        number = normalise_mobile(raw)
    except ContactError:
        number = ""
    if not number:
        raise BusinessRuleError.from_code("RIDE_MOBILE_INVALID")
    return number


def text_to(mobile: str | None, text: str, purpose: str) -> None:
    """A plain text message (English, as every SMS of the system), after the commit."""
    if mobile:
        transaction.on_commit(
            lambda: sms.queue(to_number=mobile, text=text, purpose=purpose, max_chars=SMS_CHARS)
        )


def help_line() -> str:
    """The city's hotline for the end of a text, or nothing while none is set."""
    number = city.get_city().hotline.translate(BANGLA).strip()
    return f" Help: {number}" if number else ""


# ---------------------------------------------------------------- sign-in
def start_sign_in(*, mobile: str, ip: str | None) -> None:
    """Send a code. The answer is the same for a new number, a known one and a blocked one."""
    otp.issue(
        purpose=OtpPurpose.RIDE_SIGNIN, channel=OtpChannel.SMS, target=mobile_of(mobile), ip=ip
    )


@transaction.atomic
def _open_account(mobile: str, language: str) -> RideAccount:
    account = RideAccount.objects.select_for_update().filter(mobile=mobile).first()
    if account is not None:
        return account
    try:
        with transaction.atomic():
            account = RideAccount.objects.create(mobile=mobile, language=language)
    except IntegrityError:  # two phones at once: the other one made it
        return RideAccount.objects.get(mobile=mobile)
    audit.record(
        actor=None,
        action=AuditAction.CREATE,
        entity="ride.account",
        entity_id=account.pk,
        after={"mobile": mobile},
    )
    return account


def finish_sign_in(
    *, mobile: str, code: str, device_id: str, platform: str, language: str
) -> tuple[RideAccount, tokens.Session]:
    number = mobile_of(mobile)
    otp.verify(purpose=OtpPurpose.RIDE_SIGNIN, channel=OtpChannel.SMS, target=number, code=code)
    opened = _open_account(number, language)
    now = timezone.now()
    with transaction.atomic():
        account = RideAccount.objects.select_for_update().get(pk=opened.pk)
        if account.status != AccountStatus.ACTIVE:
            # the number is proved to be theirs, so the reason may be said
            raise BusinessRuleError.from_code("RIDE_ACCOUNT_BLOCKED", status=403)
        device, _made = RideDevice.objects.update_or_create(
            account=account,
            device_id=device_id,
            defaults={"platform": platform, "last_seen_at": now},
        )
        RideAccount.objects.filter(pk=account.pk).update(last_seen_at=now)
        session = tokens.open_session(device)
        audit.record(
            actor=None,
            action=AuditAction.LOGIN,
            entity="ride.account",
            entity_id=account.pk,
            after={"platform": platform},
        )
        return account, session


# ---------------------------------------------------------------- the profile
def lock_active(account: RideAccount) -> RideAccount:
    """The account, locked and read again: a request that was on its way while the account was
    blocked or deleted writes nothing into it."""
    row = RideAccount.objects.select_for_update().get(pk=account.pk)
    if row.status != AccountStatus.ACTIVE:
        raise BusinessRuleError.from_code("RIDE_ACCOUNT_STATE")
    return row


@transaction.atomic
def update_profile(*, account: RideAccount, **fields: Any) -> RideAccount:
    allowed = {"name", "email", "language"}
    if set(fields) - allowed:
        raise TypeError("unknown profile fields")
    account = lock_active(account)
    before = {k: getattr(account, k) for k in fields}
    for key, value in fields.items():
        setattr(account, key, value)
    account.save(update_fields=[*fields, "updated_at"])
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="ride.account",
        entity_id=account.pk,
        before=before,
        after=fields,
    )
    return account


@transaction.atomic
def add_contact(*, account: RideAccount, name: str, mobile: str) -> EmergencyContact:
    number = mobile_of(mobile)
    account = lock_active(account)  # the limit is counted once
    if number == account.mobile:
        raise BusinessRuleError.from_code("RIDE_CONTACT_OWN")
    if account.contacts.count() >= MAX_CONTACTS:
        raise BusinessRuleError.from_code("RIDE_CONTACT_LIMIT", most=MAX_CONTACTS)
    if account.contacts.filter(mobile=number).exists():
        raise ConflictError.from_code("RIDE_CONTACT_TAKEN")
    # adding and removing again must not send a stranger one text after another
    tries.attempt("contact", account.pk)
    contact = EmergencyContact.objects.create(account=account, name=name, mobile=number)
    audit.record(
        actor=None,
        action=AuditAction.CREATE,
        entity="ride.contact",
        entity_id=contact.pk,
        after={"account": str(account.pk), "name": name, "mobile": number},
    )
    # the name is the rider's own text, so it is shortened and kept to letters (no links)
    who = plain_name(account.name) or "A rider"
    if tries.within("contact-pair", 1, f"{account.pk}:{number}", CONTACT_SECONDS) and tries.within(
        "contact-sms", MAX_CONTACTS, number, CONTACT_SECONDS
    ):
        text_to(
            number,
            f"{who} added you as an emergency contact in {city.get_city().short_en} Ride.",
            "RIDE_CONTACT",
        )
    return contact


def plain_name(text: str) -> str:
    """A name for a text message: ASCII letters only (the gateway), so nobody can send a link or
    another message under DSCC's name."""
    kept = "".join(c if c.isascii() and (c.isalpha() or c == " ") else " " for c in text)
    return " ".join(kept.split())[:30].strip()


@transaction.atomic
def remove_contact(*, account: RideAccount, contact_id: Any) -> bool:
    contact = account.contacts.filter(pk=contact_id).first()
    if contact is None:
        return False
    audit.record(
        actor=None,
        action=AuditAction.DELETE,
        entity="ride.contact",
        entity_id=contact.pk,
        before={"account": str(account.pk), "name": contact.name, "mobile": contact.mobile},
    )
    contact.delete()
    return True


@transaction.atomic
def delete_account(*, account: RideAccount) -> None:
    """The person leaves (spec §12): the profile is emptied and the sessions end; trips keep no
    name. The number can sign up again as somebody new."""
    from . import onboarding, trips

    account = RideAccount.objects.select_for_update().get(pk=account.pk)
    driver = getattr(account, "driver", None)
    trips.leave_all(account, driver)
    tokens.revoke_account(account)
    if driver is not None:
        onboarding.close_driver(driver, reason="account deleted by its holder")
    account.contacts.all().delete()
    account.devices.all().delete()  # with their sessions: a device names a person too
    account.mobile, account.name, account.email, account.person = None, "", "", None
    account.status, account.status_reason = AccountStatus.DELETED, ""
    account.last_seen_at = None
    account.save()
    audit.record(
        actor=None,
        action=AuditAction.DELETE,
        entity="ride.account",
        entity_id=account.pk,
        after={"action": "deleted_by_holder"},
    )


# ---------------------------------------------------------------- the officer
def need_reason(reason: str) -> str:
    text = " ".join(str(reason or "").split())
    if len(text) < 3:
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    return text[:300]


@transaction.atomic
def set_blocked(
    *, actor: Any, account_id: Any, blocked: bool, reason: str, request: Any = None
) -> RideAccount:
    why = need_reason(reason)
    account = RideAccount.objects.select_for_update().get(pk=account_id)
    now_needed = AccountStatus.ACTIVE if blocked else AccountStatus.BLOCKED
    if account.status != now_needed:
        raise BusinessRuleError.from_code("RIDE_ACCOUNT_STATE")
    before = {"status": account.status, "status_reason": account.status_reason}
    account.status = AccountStatus.BLOCKED if blocked else AccountStatus.ACTIVE
    account.status_reason = why
    account.stamp(actor)
    account.save()
    if blocked:
        tokens.revoke_account(account)
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="ride.account",
        entity_id=account.pk,
        before=before,
        after={"status": account.status, "status_reason": why},
        request=request,
    )
    name = f"{city.get_city().short_en} Ride"
    text_to(
        account.mobile,
        f"Your {name} account is blocked.{help_line()}"
        if blocked
        else f"Your {name} account is open again.",
        "RIDE_ACCOUNT",
    )
    return account


@transaction.atomic
def end_sessions(*, actor: Any, account_id: Any, reason: str, request: Any = None) -> int:
    why = need_reason(reason)
    account = RideAccount.objects.select_for_update().get(pk=account_id)
    ended = tokens.revoke_account(account)
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="ride.account",
        entity_id=account.pk,
        after={"action": "sessions_ended", "ended": ended, "reason": why},
        request=request,
    )
    return ended
