"""Seed the default notification rules and templates. Existing ones are left alone (an admin may
have edited them); ``--reset`` restores the defaults.

**X8.2:** every event that sends an e-mail also sends a text message, so the seed gives it an SMS
template and adds the SMS channel to the rules of that event. The seed is **idempotent**: a second
run changes nothing, and a row an administrator has edited is never overwritten (``--reset`` does
overwrite it, on purpose).
"""

from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.notify.defaults import DEFAULTS
from apps.notify.enums import gets_sms
from apps.notify.models import EventRule, Template
from apps.notify.sms_texts import SMS_TEXTS


def _sms_text(event_code: str, subject: str, body: str) -> dict[str, str]:
    """The four fields of an SMS template. The Bangla text is the English one: the gateway carries
    ASCII only for now, and a Bangla SMS costs more (X8.2)."""
    return {
        "subject_bn": subject,
        "subject_en": subject,
        "body_bn": body,
        "body_en": body,
    }


class Command(BaseCommand):
    help = "Seed default notification templates and event rules (safe to run again)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--reset", action="store_true", help="Overwrite edited defaults.")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        reset = options["reset"]
        made_t = made_r = 0
        for code, (rules, texts) in DEFAULTS.items():
            for audience, channels in rules:
                rule, created = EventRule.objects.get_or_create(
                    event_code=code, audience=audience, defaults={"channels": channels}
                )
                if created:
                    made_r += 1
                elif reset:
                    rule.channels, rule.is_active = channels, True
                    rule.save()
            for channel, text in texts.items():
                values = {
                    "subject_bn": text.subject_bn,
                    "subject_en": text.subject_en,
                    "body_bn": text.body_bn,
                    "body_en": text.body_en,
                }
                tpl, created = Template.objects.get_or_create(
                    event_code=code, channel=channel, defaults=values
                )
                if created:
                    made_t += 1
                elif reset and not tpl.is_edited:
                    for k, v in values.items():
                        setattr(tpl, k, v)
                    tpl.is_active = True
                    tpl.save()
        made_t += self._seed_sms_templates(reset)
        made_r += self._add_sms_channel(reset)
        from apps.notify.registration import sync_events

        events_made = sync_events()
        self.stdout.write(
            f"seed_templates: {made_t} templates, {made_r} rules, {events_made} events created"
        )

    def _seed_sms_templates(self, reset: bool) -> int:
        """The short English text of every event that also sends an e-mail (X8.2).

        A row that already exists is left alone — an administrator may have shortened it.
        """
        made = 0
        for code, english in SMS_TEXTS.items():
            values = _sms_text(code, english, english)
            tpl, created = Template.objects.get_or_create(
                event_code=code, channel="SMS", defaults=values
            )
            if created:
                made += 1
            elif reset and not tpl.is_edited:
                for k, v in values.items():
                    setattr(tpl, k, v)
                tpl.is_active = True
                tpl.save()
        return made

    def _add_sms_channel(self, reset: bool) -> int:
        """Give the rules of every e-mail event the SMS channel as well (X8.2).

        Only the rules that already have the e-mail gain it: the recipients who get the e-mail are
        the ones who get the text. The channel is added, never removed, so an administrator's own
        choice of channels survives a re-run.

        A recipient who is told **for information only** (the vehicle owner when somebody else
        pays the fine, X4.1) is left out: a text message on the phone of a person who owes
        nothing is a nuisance. The SMS channel is taken away from such a rule when an earlier run
        gave it one.
        """
        changed = 0
        for code, (rules, texts) in DEFAULTS.items():
            if "EMAIL" not in texts or code not in SMS_TEXTS:
                continue
            for audience, _channels in rules:
                rule = EventRule.objects.filter(event_code=code, audience=audience).first()
                if rule is None:
                    continue
                if not gets_sms(audience):
                    if "SMS" in rule.channels:
                        rule.channels = [c for c in rule.channels if c != "SMS"]
                        rule.save(update_fields=["channels", "updated_at"])
                        changed += 1
                    continue
                if "EMAIL" not in rule.channels:
                    continue  # the administrator took the e-mail away: no text either
                if "SMS" in rule.channels:
                    continue
                rule.channels = [*rule.channels, "SMS"]
                rule.save(update_fields=["channels", "updated_at"])
                changed += 1
        return changed
