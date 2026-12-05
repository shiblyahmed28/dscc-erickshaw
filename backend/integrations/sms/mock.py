"""Mock SMS sender for development and tests (W2.2).

Every text is stored in ``notify_sms_outbox`` (read it on the officer page ``/dev/sms-outbox``) and
also mailed to Mailpit as "SMS to +880…" so the end-to-end tests can read codes there."""

from django.conf import settings
from django.core.mail import send_mail

from .base import SmsOutcome, SmsResult


class MockSmsSender:
    def send(self, to: str, text: str, sender: str) -> SmsResult:
        from apps.notify.models import (
            SmsOutbox,  # local: the adapter must import without Django apps
        )

        SmsOutbox.objects.create(to=to, sender=sender, text=text)
        send_mail(
            subject=f"SMS to {to} [{sender}]",
            message=text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=["sms-gateway@dscc.local"],
        )
        return SmsResult(SmsOutcome.OK, "The SMS has been sent successfully.")
