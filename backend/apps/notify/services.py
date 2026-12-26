"""Notifications (P3.6): from a domain event to stored messages, and from stored messages to the
mail server. The subscriber only *queues* (cheap, deduplicated); a Celery task sends each message,
retrying with back-off, so a mail outage never touches the request that caused the event."""

import logging
import re
from datetime import date, timedelta
from email.utils import make_msgid
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, send_mail
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.html import linebreaks

from apps.core import audit, city, settings_store
from apps.core.enums import AuditAction
from apps.core.models import EventLog
from integrations.sms import text as sms_text

from . import audiences, catalogue, guard, rendering, sms
from .enums import Channel, MessageStatus, SmsStatus
from .models import EventRule, Message, Template

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5
BACKOFF_MINUTES = (1, 5, 15, 60, 240)  # wait after failure 1, 2, 3 … (the 5th failure is final)


def _copy_sms_status(message: Message, row: Any) -> None:
    """Copy the outbox row's outcome onto the event's delivery log, so the two never disagree."""
    message.attempts = row.attempts
    if row.status == SmsStatus.SENT:
        message.status = MessageStatus.SENT
        message.sent_at = row.sent_at
        message.error = ""
    elif row.status in (SmsStatus.FAILED, SmsStatus.FAILED_PERMANENT, SmsStatus.FAILED_PROVIDER):
        message.status = MessageStatus.FAILED
        message.error = (row.error or row.provider_response)[:500]
    else:  # still waiting for the next try: the outbox row keeps it
        message.status = MessageStatus.QUEUED
        message.next_attempt_at = row.next_attempt_at
        message.error = (row.error or row.provider_response)[:500]


def _recipient_values(ctx: catalogue.EventContext, rec: audiences.Recipient) -> dict[str, Any]:
    path = ctx.officer_path if rec.is_staff else ctx.citizen_path
    if rec.is_company:  # the company's own page: it cannot open the officers' pages
        path = ctx.company_path or path
        if ctx.application is not None:
            path = f"/officer/manufacturer/applications/{ctx.application.pk}"
    values = dict(ctx.values)
    values["recipient_name"] = {"bn": rec.name_bn, "en": rec.name_en}
    values["link"] = catalogue.absolute(path or (ctx.officer_path if rec.is_staff else ""))
    return values


def _address(rec: audiences.Recipient, channel: str) -> str | None:
    """Where the message goes; None when the recipient cannot be reached on this channel."""
    if channel == Channel.EMAIL:
        return rec.email or None
    if channel == Channel.SMS:
        return rec.mobile or None
    # in-app and push need an account (push also a registered device, later)
    return "" if rec.user is not None else None


_TAKA = re.compile(r"৳\s*([\d,]+)(?:\.00\b)?")
_MONTH = re.compile(
    r"\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (\d{4})\b"
)
#: what an English text says in place of a reason the officer wrote in Bangla
REASON_ELSEWHERE = "see the portal"


def plain_money(text: str) -> str:
    """``৳ 11,500.00`` as ``Tk 11,500``: the gateway carries ASCII only, and the paisa of a whole
    amount take the room of the receipt number that follows."""
    return _TAKA.sub(r"Tk \1", text)


def _plain(key: str, value: Any) -> Any:
    """A value of an English text message in characters the gateway can carry."""
    if isinstance(value, dict) and {"bn", "en"} <= set(value):
        value = value["en"] or value["bn"]
    if isinstance(value, date):
        return f"{value.day} {value:%b %Y}"
    if not isinstance(value, str):
        return value
    value = _MONTH.sub(r"\1 \2 \3", value)  # "7 January 2027" lost its year at 60 characters
    if value.isascii():
        return value
    if key == catalogue.REASON_KEY:
        return REASON_ELSEWHERE
    return plain_money(value)


def _sms_body(body_src: str, values: dict[str, Any], lang: str, event_code: str) -> str:
    """The text message, and for an English one no character the gateway cannot carry."""
    if lang == "en":
        values = {k: _plain(k, v) for k, v in values.items()}
    return _fitted_body(body_src, values, lang, event_code)


def _fitted_body(body_src: str, values: dict[str, Any], lang: str, event_code: str) -> str:
    """The body of a text message, written so that it fits the gateway's limit (X8.2).

    A text message has ``SMS_MAX_CHARS`` characters, the prefix counted. Most texts are written to
    fit; a text that carries a **free-text reason** (the officer's own words) cannot be: the
    reason is as long as the officer wrote it. When the message is too long, the reason is
    shortened to the room that is left — cut at a word boundary, never inside a number — and the
    message is written again. The whole reason stays in the e-mail, in the app and in the portal.

    When even the shortest reason does not fit, the message is cut at a word boundary by
    ``integrations.sms.text``: the application number and the amount survive, the words around
    them are shortened.
    """
    body = rendering.render(body_src, values, lang)
    limit = sms_text.limit()
    room = limit - len(sms_text.prefix()) - len(": ")
    if len(body) <= room:
        return body
    reason = values.get(catalogue.REASON_KEY)
    if reason:
        # the reason has to give way: the rest of the text (the number, the amount) is fixed
        rest = rendering.render(body_src, {**values, catalogue.REASON_KEY: ""}, lang)
        budget = room - len(rest)
        shortened = catalogue.short_reason(str(reason), budget)
        if shortened:
            body = rendering.render(body_src, {**values, catalogue.REASON_KEY: shortened}, lang)
    if len(body) > room:
        # the reason was not enough: the message is cut at a word boundary when it is queued
        # (the number and the amount survive), so this is a warning, not a failure.
        logger.warning(
            "SMS for %s is %s characters (room %s of the limit %s)",
            event_code,
            len(body),
            room,
            limit,
        )
    return body


def queue_message(
    *,
    event: EventLog,
    ctx: catalogue.EventContext,
    rec: audiences.Recipient,
    channel: str,
    template: Template,
) -> tuple[Message, bool] | None:
    """Create the message once per (event, recipient, channel); returns (message, created)."""
    to = _address(rec, channel)
    if to is None:
        return None
    if channel == Channel.SMS and not (sms.enabled(event.code) and sms.allowed(to)):
        # XR-4: SMS is switched off (all, or this event), or this number is not texted (X10.7): no
        # text is written, so no message says "SENT" for a text that never went out
        return None
    values = _recipient_values(ctx, rec)
    lang = rec.lang if rec.lang in ("bn", "en") else "bn"
    if channel == Channel.SMS:
        # X8.2: a text message is English. The gateway carries ASCII only for now and a Bangla
        # message costs more, so the short text of every event is written in English and the
        # values it uses are read in English too (``licence_kind``, ``recipient_name``).
        lang = "en"
        if (
            rec.lang == "bn"
            and (template.body_bn or "").strip()
            and settings_store.get_value("SMS_SEND_BANGLA", default=False)
        ):
            lang = "bn"  # an administrator allowed Bangla texts (master setting, default off)
    subject_src = template.subject_bn if lang == "bn" else template.subject_en
    body_src = template.body_bn if lang == "bn" else template.body_en
    subject = rendering.render_subject(subject_src or template.subject_bn, values, lang)
    if channel == Channel.SMS:
        body = _sms_body(body_src or template.body_bn, values, lang, event.code)
    else:
        body = rendering.render(body_src or template.body_bn, values, lang)
    now = timezone.now()
    in_app = channel == Channel.IN_APP
    push = channel == Channel.PUSH
    defaults = {
        "event_code": event.code,
        "recipient_user": rec.user,
        "recipient_person": None if rec.user else rec.person,
        "to_address": to,
        "language": lang,
        "subject": subject,
        "body": body,
        "link": values["link"],
        "status": (
            MessageStatus.SENT
            if in_app
            else MessageStatus.PENDING_DEVICE
            if push
            else MessageStatus.QUEUED
        ),
        "sent_at": now if in_app else None,
        "next_attempt_at": now,
    }
    try:
        with transaction.atomic():
            message, created = Message.objects.get_or_create(
                event=event, recipient_key=rec.key, channel=channel, defaults=defaults
            )
    except IntegrityError:  # a concurrent delivery of the same event created it first
        message, created = (
            Message.objects.get(event=event, recipient_key=rec.key, channel=channel),
            False,
        )
    if created and channel == Channel.SMS:
        # X8.2: the real outbox row for this text message; the ``Message`` row stays the
        # event's delivery log, this one is what the gateway is asked to send.
        sms.queue(
            to_number=to,
            text=body,
            event_code=event.code,
            purpose="EVENT",
            event=event,
            recipient_user=rec.user,
            recipient_person=rec.person,
            recipient_key=rec.key,
        )
    return message, created


def handle_event(log_id: int) -> int:
    """Turn one logged event into messages (the async subscriber calls this). Returns how many
    new messages were stored. An event with no active rule, or whose subject is gone, is a no-op."""
    event = EventLog.objects.filter(pk=log_id).first()
    if event is None:
        return 0
    rules = list(EventRule.objects.filter(event_code=event.code, is_active=True))
    if not rules:
        return 0
    ctx = catalogue.build(event.code, event.payload)
    if ctx is None:
        logger.info("no notification context for event %s #%s", event.code, event.pk)
        return 0
    templates = {
        t.channel: t for t in Template.objects.filter(event_code=event.code, is_active=True)
    }
    new_ids: list[Any] = []
    created_count = 0
    for rule in rules:
        for rec in audiences.resolve(rule.audience, ctx):
            for channel in rule.channels:
                template = templates.get(channel)
                if template is None:
                    continue
                result = queue_message(
                    event=event, ctx=ctx, rec=rec, channel=channel, template=template
                )
                if result is None or not result[1]:
                    continue
                created_count += 1
                if channel not in (Channel.IN_APP, Channel.PUSH):
                    new_ids.append(result[0].pk)
    if new_ids:
        from .tasks import send_message

        transaction.on_commit(lambda: [send_message.delay(str(i)) for i in new_ids])
    return created_count


# ------------------------------------------------------------------ sending


def _html(message: Message) -> str:
    return render_to_string(
        "email/base.html",
        {
            "subject": message.subject,
            "body_html": linebreaks(message.body),
            "link": message.link,
            "lang": message.language,
            "city": city.text_context(),
        },
    )


def _deliver_email(message: Message) -> str:
    msg_id = make_msgid(domain="dscc.local")
    mail = EmailMultiAlternatives(
        subject=message.subject,
        body=message.body + (f"\n\n{message.link}" if message.link else ""),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[message.to_address],
        headers={"Message-ID": msg_id},
    )
    mail.attach_alternative(_html(message), "text/html")
    mail.send(fail_silently=False)
    return msg_id


def _fail(message: Message, error: str) -> None:
    message.attempts += 1
    message.error = error[:500]
    if message.attempts >= MAX_ATTEMPTS:
        message.status = MessageStatus.FAILED
    else:
        wait = BACKOFF_MINUTES[min(message.attempts - 1, len(BACKOFF_MINUTES) - 1)]
        message.next_attempt_at = timezone.now() + timedelta(minutes=wait)
    message.save(update_fields=["attempts", "error", "status", "next_attempt_at", "updated_at"])


def send(message_id: Any) -> str:
    """Send one queued message now. Returns the new status ("QUEUED" when it was postponed)."""
    with transaction.atomic():
        message = Message.objects.select_for_update(skip_locked=True).filter(pk=message_id).first()
        if message is None or message.status != MessageStatus.QUEUED:
            return str(message.status) if message else ""
        if message.next_attempt_at > timezone.now():
            return MessageStatus.QUEUED
        if message.channel == Channel.EMAIL:
            verdict = guard.allow_email()
            if not verdict.allowed:  # over the Gmail cap: wait for the window, count no attempt
                message.next_attempt_at = verdict.retry_at or timezone.now() + timedelta(minutes=1)
                message.save(update_fields=["next_attempt_at", "updated_at"])
                return MessageStatus.QUEUED
        try:
            if message.channel == Channel.EMAIL:
                message.provider_ref = _deliver_email(message)
            elif message.channel == Channel.SMS:
                # X8.2: the real outbox owns the SMS. The row is written when the message is
                # queued, so it is sent (and retried) on its own.
                row = sms.outbox_row_for(message)
                message.provider_ref = f"sms-{settings.SMS_PROVIDER}"
                if row is not None:
                    sms.send(row.pk)
                    row.refresh_from_db()
                    _copy_sms_status(message, row)
                    message.save(
                        update_fields=[
                            "attempts",
                            "status",
                            "sent_at",
                            "error",
                            "provider_ref",
                            "next_attempt_at",
                            "updated_at",
                        ]
                    )
                    return str(message.status)
            else:  # in-app messages are born SENT, push waits for a device: nothing to deliver
                return str(message.status)
        except Exception as exc:
            logger.warning("sending %s failed: %s", message.pk, exc)
            _fail(message, f"{exc.__class__.__name__}: {exc}")
            return str(message.status)
        message.status = MessageStatus.SENT
        message.sent_at = timezone.now()
        message.error = ""
        message.save(update_fields=["status", "sent_at", "error", "provider_ref", "updated_at"])
        return MessageStatus.SENT


def due_ids(limit: int = 200) -> list[str]:
    now = timezone.now()
    rows = Message.objects.filter(status=MessageStatus.QUEUED, next_attempt_at__lte=now)
    return [
        str(pk)
        for pk in rows.exclude(channel__in=(Channel.IN_APP, Channel.PUSH)).values_list(
            "pk", flat=True
        )[:limit]
    ]


# ------------------------------------------------------------------ the SMS gateway's fault (X8.2)


def alert_provider_fault(payload: dict[str, Any]) -> bool:
    """Tell the operator's mailbox that the gateway refused our messages (X8.2).

    The address comes from ``SMS_LOW_CREDIT_ALERT_EMAIL``. When it is empty nobody is told by
    e-mail (the administrators still see it in the app). The key is never in the message.
    """
    to = str(getattr(settings, "SMS_LOW_CREDIT_ALERT_EMAIL", "") or "").strip()
    if not to:
        return False
    provider = str(payload.get("provider", "") or "")
    response = str(payload.get("response", "") or "")
    body = (
        f"The SMS provider ({provider}) refused our messages.\n\n"
        f"What it answered: {response}\n\n"
        "Nothing is sent by text message until this is fixed. Check SMS_PROVIDER, SMS_API_KEY "
        "and SMS_API_SECRET, and whether the account has credit."
    )
    send_mail(
        subject=f"[{provider or 'SMS'}] the gateway refused our messages",
        message=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[to],
        fail_silently=True,
    )
    return True


def resend(*, actor: Any, message: Message) -> Message:
    """Queue an email or SMS again (a FAILED one, or a SENT one the recipient did not get). The same
    row is reused, so there is never a duplicate."""
    if message.channel in (Channel.IN_APP, Channel.PUSH):
        raise ValueError("in-app and push messages are not resent")
    with transaction.atomic():
        row = Message.objects.select_for_update().get(pk=message.pk)
        before = row.status
        row.status = MessageStatus.QUEUED
        row.attempts = 0
        row.error = ""
        row.next_attempt_at = timezone.now()
        row.save(update_fields=["status", "attempts", "error", "next_attempt_at", "updated_at"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="notify.message",
            entity_id=row.pk,
            before={"status": before},
            after={"status": row.status, "resend": True},
        )
        from .tasks import send_message

        transaction.on_commit(lambda: send_message.delay(str(row.pk)))
    return row


# ------------------------------------------------------------------ in-app inbox


def inbox(user: Any) -> QuerySet[Message]:
    return Message.objects.filter(recipient_user=user, channel=Channel.IN_APP)


def unread_count(user: Any) -> int:
    return inbox(user).filter(read_at__isnull=True).count()


def mark_read(user: Any, message_id: Any) -> bool:
    return bool(
        inbox(user)
        .filter(pk=message_id, read_at__isnull=True)
        .update(read_at=timezone.now(), updated_at=timezone.now())
    )


def mark_all_read(user: Any) -> int:
    now = timezone.now()
    return int(inbox(user).filter(read_at__isnull=True).update(read_at=now, updated_at=now))


# ------------------------------------------------------------------ push devices (W2.2)


def _token_hash(token: str) -> str:
    import hashlib

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def register_device(*, user: Any, platform: str, token: str, label: str = "") -> Any:
    """Remember a device of the signed-in user (the app calls this after sign-in). The push token is
    kept only as a hash for now; the provider (a later phase) will need the token itself and gets a
    column then. Registering again refreshes ``last_seen_at`` and switches the device back on."""
    from .models import Device

    digest = _token_hash(token)
    now = timezone.now()
    device, created = Device.objects.get_or_create(
        user=user,
        token_hash=digest,
        defaults={"platform": platform, "label": label[:80], "last_seen_at": now},
    )
    if not created:
        device.platform, device.label = platform, label[:80]
        device.is_active, device.last_seen_at = True, now
        device.save(update_fields=["platform", "label", "is_active", "last_seen_at", "updated_at"])
    if created:
        audit.record(
            actor=user,
            action=AuditAction.CREATE,
            entity="notify.device",
            entity_id=device.pk,
            after={"platform": platform},
        )
    return device


def unregister_device(*, user: Any, token: str) -> bool:
    """Switch a device off (sign-out on that phone). Rows are kept."""
    from .models import Device

    changed = Device.objects.filter(
        user=user, token_hash=_token_hash(token), is_active=True
    ).update(is_active=False, updated_at=timezone.now())
    if changed:
        audit.record(
            actor=user,
            action=AuditAction.UPDATE,
            entity="notify.device",
            entity_id=_token_hash(token)[:12],
            after={"is_active": False},
        )
    return bool(changed)


def purge_sms_outbox(today: Any = None) -> int:
    """Delete mock-SMS outbox rows older than the retention days (development table only)."""
    from datetime import timedelta

    from django.conf import settings as django_settings
    from django.utils import timezone

    from .models import SmsOutbox

    days = int(getattr(django_settings, "SMS_OUTBOX_RETENTION_DAYS", 14))
    cutoff = (today or timezone.now()) - timedelta(days=days)
    deleted, _ = SmsOutbox.objects.filter(created_at__lt=cutoff).delete()
    return int(deleted)
