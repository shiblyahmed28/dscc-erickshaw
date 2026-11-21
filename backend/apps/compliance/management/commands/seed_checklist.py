# ruff: noqa: E501
"""Seed the fitness checklist v1 (BUET technical standards, docs/BUSINESS_RULES.md §4.5).
Idempotent: an existing version is left alone."""

from datetime import date
from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.compliance.models import Checklist, ChecklistItem

# code, name_bn, name_en, criteria_bn, criteria_en, mandatory, unit, limit rule
ITEMS: list[tuple[str, str, str, str, str, bool, str, str]] = [
    ("BRAKES", "ব্রেক ব্যবস্থা", "Brake system", "ব্রেক দুই চাকায় সমানভাবে কাজ করে এবং গাড়ি নিরাপদে থামায়।", "Brakes work evenly and stop the vehicle safely.", True, "", ""),
    ("LIGHTS", "বাতি ব্যবস্থা", "Lighting system", "সামনের ও পেছনের বাতি, সংকেত বাতি ও রিফ্লেক্টর সচল।", "Head, tail and signal lights and reflectors work.", True, "", ""),
    ("HORN", "হর্ন", "Horn", "হর্নের শব্দ সর্বোচ্চ সীমার মধ্যে।", "Horn level is within the maximum.", True, "dB", "HORN_MAX_DB"),
    ("SPEED_CONTROLLER", "গতি নিয়ন্ত্রক", "Speed controller", "সর্বোচ্চ গতি নির্ধারিত সীমার মধ্যে।", "Top speed is within the limit.", True, "km/h", "MAX_SPEED_KMH"),
    ("CHASSIS_BODY", "চেসিস ও বডির অবস্থা", "Chassis and body condition", "চেসিস ও বডি অক্ষত, মরিচা বা ফাটল নেই।", "Chassis and body are sound, no rust or cracks.", True, "", ""),
    ("SPEEDOMETER_ODOMETER", "স্পিডোমিটার ও ওডোমিটার", "Speedometer and odometer", "স্পিডোমিটার ও ওডোমিটার সচল।", "Speedometer and odometer work.", True, "", ""),
    ("BATTERY_MOUNTING", "ব্যাটারি সংযোজন", "Battery mounting", "ব্যাটারি নিরাপদে আটকানো ও আচ্ছাদিত।", "Batteries are secured and covered.", True, "", ""),
    ("TYRES", "টায়ার", "Tyres", "টায়ারের অবস্থা ব্যবহারযোগ্য।", "Tyres are serviceable.", False, "", ""),
    ("PASSENGER_CAPACITY_MATCHES", "আসন সংখ্যা নিবন্ধনের সাথে মিল", "Seats match the registered capacity", "আসন সংখ্যা নিবন্ধিত ধারণক্ষমতার সমান।", "The number of seats equals the registered capacity.", True, "", ""),
    ("NO_ILLEGAL_MODIFICATION", "অবৈধ পরিবর্তন নেই", "No illegal modification", "অনুমোদনহীন কোনো পরিবর্তন করা হয়নি।", "No unapproved modification has been made.", True, "", ""),
]  # fmt: skip


class Command(BaseCommand):
    help = "Seed fitness checklist v1 (safe to run again)."

    def handle(self, *args: Any, **options: Any) -> None:
        if Checklist.objects.filter(version="v1").exists():
            self.stdout.write("seed_checklist: v1 exists")
            return
        with transaction.atomic():
            checklist = Checklist.objects.create(
                version="v1",
                effective_from=date(2026, 10, 29),
                approved_ref="S.R.O. 384-Law/2026, Rule 4(2)(d), 4(11); BUET technical standards (draft)",
            )
            for order, (code, nbn, nen, cbn, cen, mandatory, unit, rule) in enumerate(ITEMS, 1):
                ChecklistItem.objects.create(
                    checklist=checklist,
                    code=code,
                    name_bn=nbn,
                    name_en=nen,
                    criteria_bn=cbn,
                    criteria_en=cen,
                    is_mandatory=mandatory,
                    sort_order=order,
                    measure_unit=unit,
                    limit_rule=rule,
                )
        self.stdout.write(f"seed_checklist: v1 created with {len(ITEMS)} items")
