"""Mock SMS sender for development and tests: instead of a real SMS an email "SMS to +880…" goes to
the configured mail server (Mailpit), so the text can be read."""

from django.conf import settings
from django.core.mail import send_mail


class MockSmsSender:
    def send(self, to: str, text: str, lang: str) -> None:
        send_mail(
            subject=f"SMS to {to} [{lang}]",
            message=text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=["sms-gateway@dscc.local"],
        )
