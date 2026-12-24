"""The real SMS outbox (X8.2): one row per text message, and the path that sends it.

Everything the system sends by SMS goes through here: the **event** messages (the short English
text next to every e-mail) and the **one-time codes** of the sign-up. A row is written *before*
the gateway is called, so a message that never arrives can be seen and explained.

Three things are worth knowing:

* **The code of a one-time message is not kept.** Such a row carries ``is_otp``; its text is
  needed only while a retry may still go out, and is erased the moment the row reaches a final
  status (sent or failed for good). The log shows "OTP (hidden)" either way.
* **A retry never sends twice.** The row is locked while it is being sent and the status moves
  from ``PENDING`` only after the gateway has answered, so two workers cannot both send.
* **A fault of the gateway is not our fault.** A wrong key or an empty account stops the retrying
  and tells the administrator — at most once an hour, so one broken key does not fill the inbox.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.core.demo_data.numbers import is_demo_mobile
from integrations.sms import SmsOutcome, get_sender, sender_name
from integrations.sms.text import fit as fit_text

from .enums import SmsStatus
from .models import SmsMessage

logger = logging.getLogger(__name__)

#: how long to wait before the next try, after failure 1, 2, 3 … (the last one is final)
BACKOFF_MINUTES = (1, 5, 15)

#: the reason the administrator is told about a broken gateway, at most once an hour
FAULT_ALERT_EVENT = "sms.provider_fault"
FAULT_ALERT_INTERVAL = timedelta(hours=1)
_FAULT_LOCK = 8_200_001  # the advisory-lock key of the alert claim


# ------------------------------------------------------------------ the outbox


def only_to() -> tuple[set[str], list[str]]:
    """``SMS_ONLY_TO`` read: the numbers (``+8801…``) and the entries that are no mobile number."""
    from apps.iam.contact import ContactError, normalise_mobile

    numbers: set[str] = set()
    unread: list[str] = []
    for entry in str(getattr(settings, "SMS_ONLY_TO", "") or "").split(","):
        if not entry.strip():
            continue
        try:
            numbers.add(normalise_mobile(entry.strip()))
        except ContactError:
            unread.append(entry.strip())
    return numbers, unread


def allowed(number: str) -> bool:
    """Whether this number may be texted. The mock reaches no phone, so it takes every number.

    With a real gateway: a demonstration or development install never texts the invented demo
    numbers (X10.4),
    and while ``SMS_ONLY_TO`` is set only the numbers it lists are texted (X10.7). A list that
    holds no readable number allows nobody.
    """
    from apps.iam.contact import ContactError, normalise_mobile

    if settings.SMS_PROVIDER == "mock":
        return True
    if (settings.ALLOW_DEMO_SEED or settings.DEBUG) and is_demo_mobile(number):
        return False
    numbers, unread = only_to()
    if not numbers and not unread:
        return True
    try:
        return normalise_mobile(number) in numbers
    except ContactError:
        return False


def enabled(event_code: str = "") -> bool:
    """Whether SMS is switched on at all, and for this event.

    ``SMS_ENABLED`` is a master setting (the administrator can turn every text message off without
    touching the environment) and ``SMS_ENABLED_<EVENT>`` switches one event off. An event code
    that is not named is on.

    The event code becomes the setting name with every dot turned into an underscore, so
    ``application.approved`` is switched off by ``SMS_ENABLED_APPLICATION_APPROVED``.
    """
    if not _bool_setting("SMS_ENABLED", True):
        return False
    if not event_code:
        return True
    return _bool_setting(f"SMS_ENABLED_{event_code.upper().replace('.', '_')}", True)


def _bool_setting(code: str, default: bool) -> bool:
    from apps.core import settings_store

    raw = settings_store.get_value(code, default=None)
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def queue(
    *,
    to_number: str,
    text: str,
    event_code: str = "",
    purpose: str = "",
    event: Any = None,
    recipient_user: Any = None,
    recipient_person: Any = None,
    recipient_key: str = "",
    is_otp: bool = False,
    max_chars: int | None = None,
) -> SmsMessage | None:
    """Write the row for one text message and hand it to the gateway.

    Returns the row (its status says what happened) or ``None`` when SMS is switched off or the
    recipient has no number.

    An OTP row carries the text only until its last attempt (a retry needs it) and is erased then
    (``_scrub``); the row is marked ``is_otp``, so the SMS log shows "OTP (hidden)" and never the
    code. The authoritative copy of the code is the hash in ``iam_otp``.

    ``max_chars`` raises the limit for this message only — the set-password link needs room for
    its URL, and a cut URL is a broken link.
    """
    number = str(to_number or "").strip()
    if not number:
        return None
    if not enabled(event_code):
        logger.info("SMS for %s skipped: SMS is switched off", event_code or purpose or "the event")
        return None
    if not allowed(number):
        logger.info(
            "SMS for %s skipped: a demo number, or not in SMS_ONLY_TO",
            event_code or purpose or "the event",
        )
        return None
    body = fit_text(str(text or ""), max_chars)  # the prefix and the limit are applied here, once
    row = SmsMessage.objects.create(
        event=event,
        event_code=event_code,
        purpose=purpose,
        recipient_user=recipient_user,
        recipient_person=recipient_person,
        recipient_key=recipient_key,
        to_number=number,
        sender=sender_name(),
        text=body,
        is_otp=is_otp,
        status=SmsStatus.PENDING,
        next_attempt_at=timezone.now(),
    )
    _dispatch(row.pk)
    return row


def _dispatch(row_id: Any) -> None:
    """Have the row sent now, off the request.

    The message goes out at once (a citizen must not wait a minute for a code); the sweep only
    comes back later for the **retries**. When the broker is down the row stays ``PENDING`` and
    the sweep picks it up.
    """
    from .tasks import send_sms  # local: tasks imports this module

    try:
        send_sms.delay(str(row_id))
    except Exception:
        logger.warning("could not queue the SMS #%s for sending", row_id)


def send(row_id: Any) -> str:
    """Send one queued message now. Returns the new status.

    The row is locked while it is being sent, so a message is never sent twice, and a row that is
    already ``SENT`` is left alone.
    """
    with transaction.atomic():
        row = SmsMessage.objects.select_for_update(skip_locked=True).filter(pk=row_id).first()
        if row is None:
            return ""
        if row.status != SmsStatus.PENDING:
            return str(row.status)
        if row.next_attempt_at > timezone.now():
            return str(row.status)
        try:
            result = get_sender().send(row.to_number, row.text, row.sender or sender_name())
        except Exception as exc:  # a missing setting, an unparseable number: try again later
            logger.warning("SMS #%s could not be sent: %s", row.pk, exc.__class__.__name__)
            return _fail(row, SmsOutcome.RETRY, f"{exc.__class__.__name__}: {exc}")
        if result.ok:
            row.status = SmsStatus.SENT
            row.sent_at = timezone.now()
            row.attempts += 1  # the count of tries, so the log shows "1" for a first-try success
            row.provider_response = result.text[:500]
            row.error = ""
            _scrub(row)
            row.save(
                update_fields=[
                    "status",
                    "sent_at",
                    "attempts",
                    "provider_response",
                    "error",
                    "text",
                    "updated_at",
                ]
            )
            return str(row.status)
        if result.outcome is SmsOutcome.PROVIDER_FAULT:
            return _fail(row, result.outcome, result.text)
        if result.outcome is SmsOutcome.PERMANENT:
            return _fail(row, result.outcome, result.text)
        return _fail(row, SmsOutcome.RETRY, result.text)


def _fail(row: SmsMessage, outcome: SmsOutcome, message: str) -> str:
    """Record a failed attempt and decide what happens next."""
    row.attempts += 1
    row.provider_response = str(message or "")[:500]
    if outcome is SmsOutcome.PROVIDER_FAULT:
        # the gateway is misconfigured or out of credit: trying again cannot help
        row.status = SmsStatus.FAILED_PROVIDER
        row.error = row.provider_response
        _alert_fault(row)
    elif outcome is SmsOutcome.PERMANENT:
        # this message will never be accepted (a bad number, an empty text)
        row.status = SmsStatus.FAILED_PERMANENT
        row.error = row.provider_response
    else:
        attempts_max = int(getattr(settings, "SMS_RETRY_MAX", 3) or 3)
        if row.attempts >= attempts_max:
            row.status = SmsStatus.FAILED
            row.error = row.provider_response
        else:
            wait = BACKOFF_MINUTES[min(row.attempts - 1, len(BACKOFF_MINUTES) - 1)]
            row.next_attempt_at = timezone.now() + timedelta(minutes=wait)
            row.status = SmsStatus.PENDING
            row.error = row.provider_response
    _scrub(row)
    row.save(
        update_fields=[
            "attempts",
            "status",
            "error",
            "provider_response",
            "next_attempt_at",
            "text",
            "updated_at",
        ]
    )
    return str(row.status)


def _scrub(row: SmsMessage) -> None:
    """Erase the text of a one-time message once no retry can need it (hard rule 17: a code or a
    set-password token is not kept in the clear in the delivery log)."""
    if row.is_otp and row.status != SmsStatus.PENDING:
        row.text = ""


# ------------------------------------------------------------------ the provider-fault alert


def _alert_fault(row: SmsMessage) -> None:
    """Tell the administrator that the gateway refused our messages — at most once an hour.

    The hour is counted from the **last alert**, not from the last failure: a broken key makes
    every message fail, and without this anchor one fault would be reported over and over.
    """
    from apps.core import events
    from apps.core.models import EventLog

    # one claim at a time (two workers failing two rows at once must send one alert), and the
    # hour is counted from NOW, not from the age of the row that failed (XR-4)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_FAULT_LOCK])
    last_alert = EventLog.objects.filter(code=FAULT_ALERT_EVENT).order_by("-at").first()
    if last_alert is not None and timezone.now() - last_alert.at < FAULT_ALERT_INTERVAL:
        return  # already told within the hour
    try:
        events.emit(
            FAULT_ALERT_EVENT,
            payload={
                "provider": str(getattr(settings, "SMS_PROVIDER", "mock")),
                "to_number": row.to_number,
                "response": row.provider_response[:200],
                "sms_id": row.pk,
            },
        )
    except Exception:
        logger.exception("could not raise the SMS provider-fault event")


# ------------------------------------------------------------------ the sweep

#: X10.7: beat starts the sweep every minute and a worker runs it, so a fresh mark proves both
SWEEP_KEY = "notify:sms_sweep"
SWEEP_KEPT_SECONDS = 600


def mark_sweep() -> None:
    """Remember that the sweep ran, and which provider the **worker** was started with."""
    cache.set(
        SWEEP_KEY,
        {"at": timezone.now(), "provider": str(settings.SMS_PROVIDER)},
        SWEEP_KEPT_SECONDS,
    )


def last_sweep() -> dict[str, Any] | None:
    return cache.get(SWEEP_KEY)


def due_ids(limit: int = 200) -> list[str]:
    """The queued messages whose time has come."""
    now = timezone.now()
    return [
        str(pk)
        for pk in SmsMessage.objects.filter(
            status=SmsStatus.PENDING, next_attempt_at__lte=now
        ).values_list("pk", flat=True)[:limit]
    ]


def outbox(*, status: str = "", search: str = "") -> QuerySet[SmsMessage]:
    """The SMS log (the admin page): the newest first, optionally filtered."""
    rows = SmsMessage.objects.all()
    if status:
        rows = rows.filter(status=status)
    if search:
        rows = rows.filter(to_number__contains=search)
    return rows


def outbox_row_for(message: Any) -> SmsMessage | None:
    """The outbox row of one event message (the ``Message`` row of an SMS)."""
    return (
        SmsMessage.objects.filter(event=message.event, recipient_key=message.recipient_key)
        .order_by("-created_at", "-id")
        .first()
    )
