"""Notification Celery tasks: send one message, and sweep the queue every minute."""

from celery import shared_task

from . import services


@shared_task(name="notify.send_message")
def send_message(message_id: str) -> str:
    return services.send(message_id)


@shared_task(name="notify.dispatch_due")
def dispatch_due() -> int:
    """Every minute: send queued messages whose time has come (retries and cap-postponed ones)."""
    ids = services.due_ids()
    for message_id in ids:
        send_message.delay(message_id)
    return len(ids)
