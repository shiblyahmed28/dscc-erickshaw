"""200 synthetic NID records (Bangla and English names), NIDs 9990000000001 to 9990000000200."""

from datetime import date, timedelta

from django.core.management.base import BaseCommand

from records.models import NidRecord

MEN = [("রহিম", "Rahim"), ("করিম", "Karim"), ("জামাল", "Jamal"), ("কামাল", "Kamal"),
       ("সুমন", "Sumon"), ("আলম", "Alam"), ("হাসান", "Hasan"), ("বাবুল", "Babul"),
       ("নাসির", "Nasir"), ("রফিক", "Rafiq")]  # fmt: skip
WOMEN = [("রহিমা", "Rahima"), ("ফাতেমা", "Fatema"), ("সালমা", "Salma"), ("নাসরিন", "Nasrin"),
         ("শিউলি", "Shiuli"), ("রুমা", "Ruma"), ("শাহানা", "Shahana"), ("লায়লা", "Laila"),
         ("পারভীন", "Parvin"), ("মর্জিনা", "Morjina")]  # fmt: skip
FAMILY = [("উদ্দিন", "Uddin"), ("মিয়া", "Mia"), ("হোসেন", "Hossain"), ("আহমেদ", "Ahmed"),
          ("খান", "Khan"), ("শেখ", "Sheikh"), ("চৌধুরী", "Chowdhury"), ("সরকার", "Sarker")]  # fmt: skip
COUNT = 200


class Command(BaseCommand):
    help = "Create (or refresh) 200 synthetic NID records starting with 999. Safe to repeat."

    def handle(self, *args, **options) -> None:
        for i in range(1, COUNT + 1):
            fam_bn, fam_en = FAMILY[i % len(FAMILY)]
            first_bn, first_en = (MEN if i % 2 else WOMEN)[i % 10]
            dad_bn, dad_en = MEN[(i * 3) % 10]
            mum_bn, mum_en = WOMEN[(i * 7) % 10]
            NidRecord.objects.update_or_create(
                nid=f"999{i:010d}",
                defaults={
                    "name_bn": f"{first_bn} {fam_bn}",
                    "name_en": f"{first_en} {fam_en}",
                    "father_name_bn": f"{dad_bn} {fam_bn}",
                    "father_name_en": f"{dad_en} {fam_en}",
                    "mother_name_bn": f"{mum_bn} বেগম",
                    "mother_name_en": f"{mum_en} Begum",
                    "date_of_birth": date(1960, 1, 1) + timedelta(days=i * 97),
                    "gender": "MALE" if i % 2 else "FEMALE",
                    "present_address": "ঢাকা (নমুনা ঠিকানা)",
                    "permanent_address": "গ্রাম (নমুনা ঠিকানা)",
                    "status": "BLOCKED" if i % 50 == 0 else "ACTIVE",
                },
            )
        self.stdout.write(
            f"seed_records: {COUNT} synthetic records (NIDs start with 999)"
        )
