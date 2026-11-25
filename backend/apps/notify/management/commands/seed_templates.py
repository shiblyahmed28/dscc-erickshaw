"""Seed the default notification rules and templates. Existing ones are left alone (an admin may
have edited them); ``--reset`` restores the defaults."""

from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.notify.defaults import DEFAULTS
from apps.notify.models import EventRule, Template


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
                elif reset:
                    for k, v in values.items():
                        setattr(tpl, k, v)
                    tpl.is_active = True
                    tpl.save()
        from apps.notify.registration import sync_events

        events_made = sync_events()
        self.stdout.write(
            f"seed_templates: {made_t} templates, {made_r} rules, {events_made} events created"
        )
