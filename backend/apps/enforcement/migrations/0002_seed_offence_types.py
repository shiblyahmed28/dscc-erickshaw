"""W10.1: seed Rule 19 offence types with fines from Police settings."""

from decimal import Decimal

from django.db import migrations
from django.utils import timezone

OFFENCES = [
    ("R19-NOREG", "নিবন্ধন ছাড়া গাড়ি চালানো", "Driving without registration", "500"),
    ("R19-OVERSPEED", "অতিরিক্ত গতিতে গাড়ি চালানো", "Over speeding", "1000"),
    ("R19-PASSENGER", "অধিক যাত্রী বহন", "Carrying too many passengers", "500"),
    ("R19-BATTERY", "অনুমোদিত ছাড়া ব্যাটেরি ব্যবহার", "Unauthorised battery", "750"),
    ("R19-MOTOR", "মোটর বা কাঠামো পরিবর্তন", "Modified motor/structure", "1500"),
    ("R19-AREA", "নিষিদ্ধ এলাকায় গাড়ি চালানো", "Driving in prohibited area", "1000"),
    ("R19-DANGEROUS", "ঝুঁকিপূর্ণ গাড়ি চালানো", "Dangerous driving", "2000"),
    ("R19-GOODS", "পণ্য বহন", "Carrying goods", "500"),
    ("R19-SIGNAL", "সাম নட(board) উপেক্ষা", "Ignoring signals", "500"),
    ("R19-FLEE", "দুর্ঘটনার পর পলায়ন", "Fleeing after accident", "5000"),
]


def forwards(apps, schema_editor):
    EnfOffenceType = apps.get_model("enforcement", "EnfOffenceType")
    now = timezone.now()
    objs = [
        EnfOffenceType(
            offence_code=code,
            title_bn=title_bn,
            title_en=title_en,
            description_bn=f"{title_bn} — Rule 19 offence.",
            description_en=f"{title_en} — Rule 19 offence.",
            fine_amount=Decimal(fine),
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        for code, title_bn, title_en, fine in OFFENCES
    ]
    EnfOffenceType.objects.bulk_create(objs)


def backwards(apps, schema_editor):
    EnfOffenceType = apps.get_model("enforcement", "EnfOffenceType")
    EnfOffenceType.objects.filter(
        offence_code__in=[o[0] for o in OFFENCES]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("enforcement", "0001_initial"),
        ("core", "0011_w12_versioned_settings"),  # was "__latest__" (G5-9)
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
