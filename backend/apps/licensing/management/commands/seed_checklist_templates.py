# ruff: noqa: RUF001, S106  (Bangla digits; pass_setting names a setting, not a password)
"""Seed one starter template per checklist kind from ``REVISION_X.md`` §8 (X3.3). Idempotent: a
kind that has any template is left alone (administrators publish new versions in the screens)."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.licensing import checklists
from apps.licensing.enums import ChecklistKind
from apps.licensing.models import ChecklistTemplate


def yes(code: str, bn: str, en: str, **kw: Any) -> dict[str, Any]:
    return {"code": code, "name_bn": bn, "name_en": en, "item_type": "YES_NO", **kw}


def number(code: str, bn: str, en: str, unit: str, **kw: Any) -> dict[str, Any]:
    return {"code": code, "name_bn": bn, "name_en": en, "item_type": "NUMBER", "unit": unit, **kw}


def marks(code: str, bn: str, en: str, top: int = 100) -> dict[str, Any]:
    return {"code": code, "name_bn": bn, "name_en": en, "item_type": "SCORE", "max_score": top}


def text(code: str, bn: str, en: str, **kw: Any) -> dict[str, Any]:
    return {
        "code": code,
        "name_bn": bn,
        "name_en": en,
        "item_type": "TEXT",
        "is_mandatory": False,
        **kw,
    }


def section(code: str, bn: str, en: str, items: list[dict[str, Any]], **kw: Any) -> dict[str, Any]:
    return {"code": code, "name_bn": bn, "name_en": en, "items": items, **kw}


def _exam_part(code: str, bn: str, en: str) -> dict[str, Any]:
    # REVISION_X §8.3: each part reaches DL_EXAM_PASS_PERCENT
    return section(
        code,
        bn,
        en,
        [marks("marks", "প্রাপ্ত নম্বর (১০০-এর মধ্যে)", "Marks (out of 100)")],
        pass_setting="DL_EXAM_PASS_PERCENT",
    )


_SOLAR = yes(
    "solar_net_metering",
    "সৌর প্যানেল ও নেট মিটারিং আছে (বিধি ১১(৫))",
    "Solar panels and net metering (Rule 11(5))",
    is_mandatory=False,
)
_LEGAL_POWER = yes(
    "legal_electricity", "বৈধ বিদ্যুৎ সংযোগ (বিধি ১১(৭))", "Legal electricity connection (Rule 11(7))"
)
_FIRE = yes("fire_safety", "অগ্নি নিরাপত্তা ব্যবস্থা আছে", "Fire safety arrangements in place")
_BATTERY = yes(
    "battery_storage",
    "ব্যাটারি সংরক্ষণ ও অপসারণ ব্যবস্থা (বিধি ১৪-১৫)",
    "Battery storage and disposal (Rules 14 and 15)",
)
_SITE_PHOTO = text("site_photo", "স্থানের ছবি ও মন্তব্য", "Site photo and remarks", photo_required=True)

TEMPLATES: dict[str, tuple[str, str, list[dict[str, Any]]]] = {
    ChecklistKind.FACTORY: (
        "কারখানা পরিদর্শন",
        "Factory visit",
        [
            section(
                "works",
                "কারখানা",
                "Factory",
                [
                    yes(
                        "address_matches",
                        "ঠিকানা আবেদনের সাথে মেলে",
                        "The address matches the application",
                    ),
                    yes("production_facility", "উৎপাদন ব্যবস্থা আছে", "Production facility present"),
                    yes(
                        "battery_mounting",
                        "ব্যাটারি স্থাপনের নিরাপদ ব্যবস্থা",
                        "Safe battery mounting arrangement",
                    ),
                    text("factory_photo", "কারখানার ছবি", "Factory photo", photo_required=True),
                ],
            ),
            section(
                "quality",
                "মান নিয়ন্ত্রণ ও ব্যাটারি ফেরত",
                "Quality control and take-back",
                [
                    yes(
                        "quality_control",
                        "মান নিয়ন্ত্রণ ব্যবস্থা চালু",
                        "A quality control process is in use",
                    ),
                    yes(
                        "battery_take_back",
                        "ব্যবহৃত ব্যাটারি ফেরত নেওয়ার ব্যবস্থা",
                        "Used battery take-back arrangement",
                    ),
                ],
            ),
        ],
    ),
    ChecklistKind.MODEL_TEST: (
        "মডেল পরীক্ষা",
        "Model test",
        [
            section(
                "safety",
                "নিরাপত্তা",
                "Safety",
                [
                    yes("brakes", "ব্রেক সঠিকভাবে কাজ করে", "Brakes work correctly"),
                    yes("lights", "বাতি ও সিগন্যাল কাজ করে", "Lights and signals work"),
                    number(
                        "horn",
                        "হর্নের শব্দমাত্রা",
                        "Horn level",
                        "dB",
                        max_setting="CHASSIS_MAX_HORN_DB",
                    ),
                    number(
                        "top_speed",
                        "সর্বোচ্চ গতি",
                        "Top speed",
                        "km/h",
                        max_setting="CHASSIS_MAX_SPEED_LIMITER_KMH",
                    ),
                ],
            ),
            section(
                "speedometer",
                "স্পিডোমিটার",
                "Speedometer",
                [
                    number(
                        "reading_15",
                        "১৫ কিমি/ঘণ্টায় রিডিং",
                        "Reading at 15 km/h",
                        "km/h",
                        target_value=15,
                        tolerance_setting="SPEEDOMETER_TOLERANCE_PERCENT",
                    ),
                    number(
                        "reading_25",
                        "২৫ কিমি/ঘণ্টায় রিডিং",
                        "Reading at 25 km/h",
                        "km/h",
                        target_value=25,
                        tolerance_setting="SPEEDOMETER_TOLERANCE_PERCENT",
                    ),
                ],
            ),
            section(
                "build",
                "গঠন",
                "Build",
                [
                    yes("dimensions", "মাপ বিবরণীর সাথে মেলে", "Dimensions match the specification"),
                    yes("battery_mount", "ব্যাটারি নিরাপদে বসানো", "Battery mounted safely"),
                    text("model_photo", "মডেলের ছবি", "Model photo", photo_required=True),
                ],
            ),
        ],
    ),
    ChecklistKind.DL_EXAM: (
        "ড্রাইভিং পরীক্ষা",
        "Driving exam",
        [
            _exam_part("written", "লিখিত", "Written"),
            _exam_part("oral", "মৌখিক", "Oral"),
            _exam_part("practical", "ব্যবহারিক", "Practical"),
        ],
    ),
    ChecklistKind.GARAGE_SITE: (
        "গ্যারেজ পরিদর্শন",
        "Garage site visit",
        [
            section(
                "premises",
                "প্রাঙ্গণ",
                "Premises",
                [
                    yes(
                        "address_matches",
                        "ঠিকানা আবেদনের সাথে মেলে",
                        "The address matches the application",
                    ),
                    number(
                        "capacity",
                        "রাখা যায় এমন ই-রিকশার সংখ্যা",
                        "E-rickshaws it can hold",
                        "",
                        min_value=1,
                    ),
                    _SITE_PHOTO,
                ],
            ),
            section(
                "utilities",
                "বিদ্যুৎ ও নিরাপত্তা",
                "Power and safety",
                [_LEGAL_POWER, _SOLAR, _FIRE, _BATTERY],
            ),
        ],
    ),
    ChecklistKind.CHARGING_SITE: (
        "চার্জিং পয়েন্ট পরিদর্শন",
        "Charging point visit",
        [
            section(
                "chargers",
                "চার্জার",
                "Chargers",
                [
                    number("charger_count", "চার্জারের সংখ্যা", "Number of chargers", "", min_value=1),
                    number("power_kw", "মোট ক্ষমতা", "Total power", "kW", min_value=0),
                    yes(
                        "government_approval",
                        "চার্জিং স্টেশনের সরকারি অনুমোদন (বিধি ১১(৬))",
                        "Government approval for the charging station (Rule 11(6))",
                    ),
                    _SITE_PHOTO,
                ],
            ),
            section(
                "utilities",
                "বিদ্যুৎ ও নিরাপত্তা",
                "Power and safety",
                [_LEGAL_POWER, _SOLAR, _FIRE, _BATTERY],
            ),
        ],
    ),
}


class Command(BaseCommand):
    help = "Seed the starter checklist templates (X3.3)."

    def handle(self, *args: Any, **options: Any) -> None:
        made = 0
        for kind, (name_bn, name_en, sections) in TEMPLATES.items():
            if ChecklistTemplate.objects.filter(kind=kind).exists():
                continue
            checklists.publish_template(
                actor=None, kind=kind, name_bn=name_bn, name_en=name_en, sections=sections
            )
            made += 1
        self.stdout.write(f"seed_checklist_templates: {made} created")
