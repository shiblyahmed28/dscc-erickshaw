"""Seed the Rule 19 offences and their first fine versions (X1.3). Idempotent: an offence that
exists is left alone, and one without any fine version gets the default as its first version.

Rule 19 names the offences but no amounts: the amounts below are the defaults the system started
with (W10.1); the police administrator sets the real ones in Police settings ("Offences and
fines"), from a date, and cases filed earlier keep their own amount."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.enforcement.models import EnfOffenceFine, EnfOffenceType
from apps.enforcement.offences import RULE_REF

FROM_GAZETTE = date(2026, 10, 29)  # the same start as the FINE fee row

# code, Bangla, English, default fine (BDT)
OFFENCES: tuple[tuple[str, str, str, str], ...] = (
    ("R19-NOREG", "নিবন্ধন ছাড়া গাড়ি চালানো", "Driving without registration", "500"),
    ("R19-OVERSPEED", "অতিরিক্ত গতিতে গাড়ি চালানো", "Over speeding", "1000"),
    ("R19-PASSENGER", "অধিক যাত্রী বহন", "Carrying too many passengers", "500"),
    ("R19-BATTERY", "অনুমোদিত ছাড়া ব্যাটেরি ব্যবহার", "Unauthorised battery", "750"),
    ("R19-MOTOR", "মোটর বা কাঠামো পরিবর্তন", "Modified motor/structure", "1500"),
    ("R19-AREA", "নিষিদ্ধ এলাকায় গাড়ি চালানো", "Driving in prohibited area", "1000"),
    ("R19-DANGEROUS", "ঝুঁকিপূর্ণ গাড়ি চালানো", "Dangerous driving", "2000"),
    ("R19-GOODS", "পণ্য বহন", "Carrying goods", "500"),
    ("R19-SIGNAL", "ট্রাফিক সংকেত অমান্য করা", "Ignoring signals", "500"),
    ("R19-FLEE", "দুর্ঘটনার পর পলায়ন", "Fleeing after accident", "5000"),
)


class Command(BaseCommand):
    help = "Seed the Rule 19 offences and their first fine versions (Police settings)."

    def handle(self, *args: Any, **options: Any) -> None:
        made = versions = 0
        with transaction.atomic():
            for code, title_bn, title_en, fine in OFFENCES:
                offence, created = EnfOffenceType.objects.get_or_create(
                    offence_code=code,
                    defaults={
                        "title_bn": title_bn,
                        "title_en": title_en,
                        "description_bn": f"{title_bn} — Rule 19 offence.",
                        "description_en": f"{title_en} — Rule 19 offence.",
                        "rule_ref": RULE_REF,
                        "is_active": True,
                    },
                )
                made += created
                if not EnfOffenceFine.objects.filter(offence_type=offence).exists():
                    EnfOffenceFine.objects.create(
                        code=code,
                        offence_type=offence,
                        fine_amount=Decimal(fine),
                        repeat_amount=Decimal(fine),
                        vat_applicable=False,
                        effective_from=FROM_GAZETTE,
                    )
                    versions += 1
        self.stdout.write(f"seed_offences: {made} offences, {versions} fine versions created")
