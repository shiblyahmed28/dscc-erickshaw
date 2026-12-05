"""Send one test text message through the configured gateway (X8.2).

    python manage.py sms_test 01712345678

It tells the operator whether the gateway works: the provider's own answer is printed (never the
key, never the request). The number is normalised the same way a citizen's is, so a wrong number
is refused before anything is sent.

The message goes through the **outbox**, exactly like every other text message, so the SMS log
shows the test as well. The command sends it now (not on the next sweep).
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.iam.contact import ContactError, normalise_mobile

from ... import sms as sms_service
from ...enums import SmsStatus


class Command(BaseCommand):
    help = "Send one test text message through the configured SMS provider."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("phone", help="the mobile number, e.g. 01712345678")
        parser.add_argument(
            "--text", default="", help="the message (a short test message by default)"
        )

    def handle(self, *args: Any, **options: Any) -> None:
        raw = str(options.get("phone") or "").strip()
        try:
            number = normalise_mobile(raw)
        except ContactError as exc:
            raise CommandError(f"{raw} is not a Bangla mobile number ({exc.code}).") from exc
        text = str(options.get("text") or "").strip() or "test SMS"
        row = sms_service.queue(to_number=number, text=text, purpose="TEST", is_otp=False)
        if row is None:
            raise CommandError(
                "nothing was sent: SMS is switched off (the setting SMS_ENABLED), or the number "
                "is empty."
            )
        row.refresh_from_db()
        answer = row.provider_response or row.error or ""
        if row.status == SmsStatus.SENT:
            self.stdout.write(self.style.SUCCESS(f"sent to {number}: {answer or 'OK'}"))
            self.stdout.write(f"outbox row #{row.pk}: {row.status}")
            return
        self.stderr.write(f"the gateway refused it ({row.status}): {answer}")
        raise CommandError("the test message did not go out")
