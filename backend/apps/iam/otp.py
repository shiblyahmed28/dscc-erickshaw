"""One-time codes and links for citizens (W2.1, ADR-W-016; X8.2).

A code is 6 digits, valid 10 minutes, 5 tries, one resend a minute, 5 codes an hour per contact
and per address (all from settings). Only HMAC hashes are stored (``iam_otp``). Delivery goes
through the email backend or the ``SmsSender`` adapter (a real gateway since X8.2).

**X8.2:** a code goes by SMS or by e-mail, whichever the citizen chose, and the SMS text is the
prompt's short shape (``DSCC: OTP 482913. Valid 10 min. Do not share.``) — for the purposes where
a resend replaces the code (sign-up, reset, adding a contact) one code per contact is open at a
time: asking for a new one kills the old. A handover keeps its own code (see
``REPLACING_PURPOSES``).
"""

import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.mail import send_mail
from django.db import connection, transaction
from django.db.models import F
from django.utils import timezone

from apps.core import audit, city
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits

from .enums import OtpChannel, OtpPurpose
from .models import Otp, User

#: The purposes where a new code **replaces** the older open one of the same contact (X8.2): the
#: citizen asks for a code again, so the code they already typed must not work any more.
#:
#: A **handover** is not one of them: every handover keeps its own code and is checked against its
#: own row (``verify_id``), so a second vehicle's handover must not kill the first one's code.
#: The set-password link is not one of them either: it is a link, not a code.
REPLACING_PURPOSES = (
    OtpPurpose.SIGNUP,
    OtpPurpose.RESET,
    OtpPurpose.ADD_CONTACT,
    OtpPurpose.RIDE_SIGNIN,
)

RIDE_PURPOSES = (OtpPurpose.RIDE_SIGNIN, OtpPurpose.RIDE_LICENCE, OtpPurpose.RIDE_OWNER)
CONSENT_SMS_CHARS = 160  # one full text message

# {name_bn}, {short_bn}, {short_en} are the city's (``core.city``, X2.5); ``_names()`` fills them
_TEXT = {
    OtpPurpose.SIGNUP: (
        "{name_bn} ই-রিকশা: আপনার নিবন্ধনের কোড {code}। কোডটি {minutes} মিনিট চলবে। কাউকে জানাবেন না।",
        "{short_en} e-rickshaw: your sign-up code is {code}. "
        "It is valid for {minutes} minutes. Do not share it.",
    ),
    OtpPurpose.RESET: (
        "{name_bn} ই-রিকশা: পাসওয়ার্ড রিসেটের কোড {code}। কোডটি {minutes} মিনিট চলবে। কাউকে জানাবেন না।",
        "{short_en} e-rickshaw: your password reset code is {code}. "
        "It is valid for {minutes} minutes. Do not share it.",
    ),
    OtpPurpose.ADD_CONTACT: (
        "{name_bn} ই-রিকশা: যোগাযোগের তথ্য যাচাইয়ের কোড {code}। কোডটি {minutes} মিনিট চলবে।",
        "{short_en} e-rickshaw: your code to confirm this contact is {code}. "
        "It is valid for {minutes} minutes.",
    ),
}
_TEXT[OtpPurpose.HANDOVER] = (
    "{name_bn} ই-রিকশা: নথি গ্রহণের কোড {code}। শুধু {short_bn} ডেস্কের কর্মকর্তাকে "
    "বলুন। কোডটি {minutes} মিনিট চলবে।",
    "{short_en} e-rickshaw: your document collection code is {code}. Tell it only to the "
    "officer at the {short_en} desk. It is valid for {minutes} minutes.",
)
_LINK_TEXT = (
    "{name_bn} ই-রিকশা: আপনার অ্যাকাউন্ট তৈরি হয়েছে। পাসওয়ার্ড দিতে এই লিংকে যান (২৪ ঘণ্টা চলবে): {url}",
    "{short_en} e-rickshaw: your account was created. "
    "Set your password here (valid 24 hours): {url}",
)

# X8.2: the short English text of a code sent by SMS. The prefix (``DSCC``) and the limit
# (``SMS_MAX_CHARS``) are added by ``integrations.sms.text.fit``, so a code is never cut.
_SMS_TEXT = {
    OtpPurpose.SIGNUP: "OTP {code}. Valid {minutes} min. Do not share.",
    OtpPurpose.RESET: "Password reset OTP {code}. Valid {minutes} min. Do not share.",
    OtpPurpose.ADD_CONTACT: "OTP {code}. Valid {minutes} min. Do not share.",
    OtpPurpose.HANDOVER: "Collection code {code}. Valid {minutes} min.",
    OtpPurpose.RIDE_SIGNIN: "Ride app OTP {code}. Valid {minutes} min. Do not share.",
    OtpPurpose.RIDE_LICENCE: "Ride driver code {code}. Valid {minutes} min. Do not share.",
}


def _names() -> dict[str, str]:
    c = city.get_city()
    return {"name_bn": c.name_bn, "short_bn": c.short_bn, "short_en": c.short_en}


def _digest(*parts: str) -> str:
    key = settings.PII_HASH_PEPPER.encode("utf-8")
    return hmac.new(key, "\x1f".join(parts).encode("utf-8"), hashlib.sha256).hexdigest()


def target_hash(channel: str, normalised: str) -> str:
    return _digest("target", channel, normalised)


def _code_hash(otp_id: object, code: str) -> str:
    return _digest("code", str(otp_id), code)


def _dispatch(
    channel: str, target: str, text_bn: str, text_en: str, lang: str, purpose: str = ""
) -> None:
    """Hand the message to a worker so the answer takes the same time whether or not anything is
    sent (no account-existence timing oracle) and a mail or SMS failure never reaches the caller."""
    from .tasks import deliver_message  # local: tasks imports this module

    deliver_message.delay(channel, target, text_bn, text_en, lang, purpose)


def deliver(
    channel: str,
    target: str,
    text_bn: str,
    text_en: str,
    *,
    lang: str = "bn",
    purpose: str = "",
) -> None:
    """Send a message by email or SMS. Never logs the target or the text.

    X8.2: an SMS goes through the real outbox (``notify.sms``), so it is retried when the gateway
    has a moment of trouble and it appears in the SMS log. The outbox row of a one-time code is
    marked ``is_otp``: the log shows "OTP (hidden)" and never the code.
    """
    text = text_en if lang == "en" else text_bn
    if channel == OtpChannel.EMAIL:
        send_mail(
            subject=(
                f"{city.get_city().short_en} e-rickshaw"
                if lang == "en"
                else f"{city.get_city().name_bn} ই-রিকশা"
            ),
            message=text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[target],
        )
    else:
        from apps.notify import sms

        if purpose == OtpPurpose.SET_PASSWORD:
            # the link needs room for its URL; the token itself is never stored
            sms.queue(
                to_number=target,
                text=text,
                purpose=str(OtpPurpose.SET_PASSWORD),
                is_otp=True,
                max_chars=settings.SMS_LINK_MAX_CHARS,
            )
        else:
            sms.queue(
                to_number=target,
                text=text,
                purpose=str(OtpPurpose(purpose)),
                is_otp=True,
                # the owner's text names the driver, the licence and the e-rickshaw (RD1.2)
                max_chars=CONSENT_SMS_CHARS if purpose == OtpPurpose.RIDE_OWNER else None,
            )


def _check_limits(
    *, thash: str, purpose: str, ip: str | None, now, channel: str = "", target: str = ""
) -> None:
    hour_ago = now - timedelta(hours=1)
    mine = Otp.objects.filter(target_hash=thash, created_at__gte=hour_ago)
    latest = mine.filter(purpose=purpose).order_by("-created_at").first()  # resend: per purpose
    if latest is not None:
        wait = settings.OTP_RESEND_SECONDS - int((now - latest.created_at).total_seconds())
        if wait > 0:
            raise BusinessRuleError.from_code("OTP_TOO_SOON", seconds=wait)
    if mine.count() >= settings.OTP_MAX_PER_HOUR:
        raise BusinessRuleError.from_code("OTP_RATE_LIMIT")
    if channel == OtpChannel.SMS and target:
        # X8.2: a phone gets its own cap on the codes sent to it in an hour (every code costs)
        sent_to_phone = Otp.objects.filter(
            channel=OtpChannel.SMS, target_hint=target, created_at__gte=hour_ago
        ).count()
        if sent_to_phone >= settings.OTP_MAX_SMS_PER_PHONE_PER_HOUR:
            raise BusinessRuleError.from_code("OTP_RATE_LIMIT")
    if ip:
        # the app and the portals count apart: riders behind one address must not use up the
        # portal's few codes, and the other way round
        here = Otp.objects.filter(ip=ip, created_at__gte=hour_ago)
        if purpose in RIDE_PURPOSES:
            here = here.filter(purpose__in=RIDE_PURPOSES)
            most = settings.RIDE_OTP_MAX_PER_IP_PER_HOUR
        else:
            here = here.exclude(purpose__in=RIDE_PURPOSES)
            most = settings.OTP_MAX_PER_IP_PER_HOUR
        if here.count() >= most:
            raise BusinessRuleError.from_code("OTP_RATE_LIMIT")


def issue(
    *,
    purpose: str,
    channel: str,
    target: str,
    ip: str | None = None,
    user: User | None = None,
    send: bool = True,
    lang: str = "bn",
    sms_text: str | None = None,
) -> Otp:
    """Create a code and send it. ``send=False`` still counts against the limits (used when the
    answer must look the same whether or not the account exists). ``sms_text`` replaces the usual
    text of an SMS: it holds ``{code}`` and says what the code is for (RD1.2, the owner's
    consent).

    X8.2: for the purposes where a resend **replaces** the code (sign-up, password reset, adding a
    contact), only **one** code per (purpose, contact) is open at a time — asking for a new one
    kills the old, so a code the citizen already typed cannot be used after a resend.

    A **handover** is different: every handover keeps its own code and is checked against its own
    row (``verify_id``), so a second vehicle's handover must not kill the first one's code. The
    same goes for the set-password link, which is a link and not a code.
    """
    now = timezone.now()
    thash = target_hash(channel, target)
    # XR-4 (hard rule 5): the limits are counted and the row written under one lock per contact, so
    # parallel requests cannot all see "none yet" and each send a paid SMS
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [thash])
        return _issue_locked(
            purpose=purpose,
            channel=channel,
            target=target,
            ip=ip,
            user=user,
            send=send,
            lang=lang,
            sms_text=sms_text,
            now=now,
            thash=thash,
        )


def _issue_locked(
    *,
    purpose: str,
    channel: str,
    target: str,
    ip: str | None,
    user: User | None,
    send: bool,
    lang: str,
    sms_text: str | None,
    now: Any,
    thash: str,
) -> Otp:
    _check_limits(thash=thash, purpose=purpose, ip=ip, now=now, channel=channel, target=target)
    code = "".join(str(secrets.randbelow(10)) for _ in range(settings.OTP_LENGTH))
    otp = Otp(
        purpose=purpose,
        channel=channel,
        target_hash=thash,
        target_hint=target,
        user=user,
        ip=ip or None,
        expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS),
    )
    otp.code_hash = _code_hash(otp.pk, code)
    otp.save()
    # X8.2: the older open codes of this contact and purpose are dead from now on — but only for
    # the purposes where a new code replaces the old one (a handover code belongs to its handover)
    if purpose in REPLACING_PURPOSES:
        Otp.objects.filter(purpose=purpose, target_hash=thash, consumed_at__isnull=True).exclude(
            pk=otp.pk
        ).update(consumed_at=now)
    if send:
        minutes = settings.OTP_TTL_SECONDS // 60
        if channel == OtpChannel.SMS:
            text = sms_text or _SMS_TEXT.get(OtpPurpose(purpose), _SMS_TEXT[OtpPurpose.SIGNUP])
            # the raw text: the prefix and the cut are added once, by the outbox
            body = text.format(code=code, minutes=minutes)
            _dispatch(channel, target, body, body, "en", purpose)
        else:
            bn, en = _TEXT[OtpPurpose(purpose)]
            _dispatch(
                channel,
                target,
                bn.format(code=code, minutes=bn_digits(minutes), **_names()),
                en.format(code=code, minutes=minutes, **_names()),
                lang,
                purpose,
            )
    return otp


def verify(*, purpose: str, channel: str, target: str, code: str) -> Otp:
    """Check a code against the newest open one for this contact and purpose, and use it up.

    Every wrong try is counted (and kept even though the request then fails); after the allowed
    tries the code is dead. One neutral error for wrong, expired, used and exhausted codes."""
    now = timezone.now()
    thash = target_hash(channel, target)
    otp = (
        Otp.objects.filter(
            purpose=purpose,
            target_hash=thash,
            consumed_at__isnull=True,
            expires_at__gt=now,
            attempts__lt=settings.OTP_MAX_ATTEMPTS,
        )
        .order_by("-created_at")
        .first()
    )
    if otp is None:
        raise BusinessRuleError.from_code("OTP_INVALID")
    return _use(otp, purpose, code, now)


def verify_id(*, otp_id: UUID | str, purpose: str, code: str) -> Otp:
    """Check a code against **this** code row only (a handover keeps its own code, so another
    code of the same contact is never touched or burnt), with the same counting and use-up rules."""
    now = timezone.now()
    otp = Otp.objects.filter(
        pk=otp_id,
        purpose=purpose,
        consumed_at__isnull=True,
        expires_at__gt=now,
        attempts__lt=settings.OTP_MAX_ATTEMPTS,
    ).first()
    if otp is None:
        raise BusinessRuleError.from_code("OTP_INVALID")
    return _use(otp, purpose, code, now)


def _use(otp: Otp, purpose: str, code: str, now: object) -> Otp:
    # one conditional update: parallel guesses cannot each read "0 tries so far"
    counted = Otp.objects.filter(
        pk=otp.pk, consumed_at__isnull=True, attempts__lt=settings.OTP_MAX_ATTEMPTS
    ).update(attempts=F("attempts") + 1)
    if counted != 1:
        raise BusinessRuleError.from_code("OTP_INVALID")
    good = hmac.compare_digest(otp.code_hash, _code_hash(otp.pk, str(code).strip()))
    if not good:
        if otp.attempts + 1 >= settings.OTP_MAX_ATTEMPTS:
            audit.record(
                actor=otp.user,
                action=AuditAction.UPDATE,
                entity="iam.otp",
                entity_id=otp.pk,
                after={"action": "otp_locked", "purpose": purpose, "contact": otp.target_hint},
            )
        raise BusinessRuleError.from_code("OTP_INVALID")
    used = Otp.objects.filter(pk=otp.pk, consumed_at__isnull=True).update(consumed_at=now)
    if used != 1:  # a parallel request used it first
        raise BusinessRuleError.from_code("OTP_INVALID")
    return otp


# ---------------------------------------------------------------- set-password links (counter)


def issue_set_password_link(*, user: User, channel: str, target: str, lang: str = "bn") -> Otp:
    """A one-time link for an account made at the counter (24 hours). The token is random and kept
    only as a hash; the link text goes to the citizen's mobile or email."""
    now = timezone.now()
    token = secrets.token_urlsafe(32)
    otp = Otp(
        purpose=OtpPurpose.SET_PASSWORD,
        channel=channel,
        target_hash=target_hash(channel, target),
        target_hint=target,
        user=user,
        expires_at=now + timedelta(hours=settings.SET_PASSWORD_LINK_HOURS),
    )
    otp.code_hash = _digest("link", token)
    otp.save()
    from apps.core import links  # local: links needs settings only

    url = f"{links.citizen_base()}/citizen/set-password?token={token}"
    _dispatch(
        channel,
        target,
        _LINK_TEXT[0].format(url=url, **_names()),
        _LINK_TEXT[1].format(url=url, **_names()),
        lang,
        str(OtpPurpose.SET_PASSWORD),
    )
    return otp


def redeem_set_password_link(token: str) -> Otp:
    now = timezone.now()
    otp = (
        Otp.objects.filter(
            purpose=OtpPurpose.SET_PASSWORD,
            code_hash=_digest("link", str(token)),
            consumed_at__isnull=True,
            expires_at__gt=now,
        )
        .select_related("user")
        .first()
    )
    if otp is None or otp.user is None:
        raise BusinessRuleError.from_code("SET_PASSWORD_LINK_INVALID")
    used = Otp.objects.filter(pk=otp.pk, consumed_at__isnull=True).update(consumed_at=now)
    if used != 1:
        raise BusinessRuleError.from_code("SET_PASSWORD_LINK_INVALID")
    return otp
