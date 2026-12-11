"""Notification Celery tasks: send one message, and sweep the queue every minute."""

from celery import shared_task

from . import services, sms


@shared_task(name="notify.send_message")
def send_message(message_id: str) -> str:
    return services.send(message_id)


@shared_task(name="notify.purge_sms_outbox")
def purge_sms_outbox() -> int:
    """Daily: the mock provider's outbox is a development table that would grow without limit;
    rows older than ``SMS_OUTBOX_RETENTION_DAYS`` are deleted (no real message is lost)."""
    return services.purge_sms_outbox()


@shared_task(name="notify.dispatch_due")
def dispatch_due() -> int:
    """Every minute: send queued messages whose time has come (retries and cap-postponed ones)."""
    ids = services.due_ids()
    for message_id in ids:
        send_message.delay(message_id)
    return len(ids)


@shared_task(name="notify.dispatch_due_sms")
def dispatch_due_sms() -> int:
    """Every minute: send the queued text messages whose time has come (the retries of X8.2)."""
    sms.mark_sweep()
    ids = sms.due_ids()
    for row_id in ids:
        send_sms.delay(row_id)
    return len(ids)


@shared_task(name="notify.send_sms")
def send_sms(row_id: str) -> str:
    """Send one queued text message. A temporary fault is retried by the sweep; a refused gateway
    is not (it is the operator's problem, and the administrator is told once an hour)."""
    return sms.send(row_id)
