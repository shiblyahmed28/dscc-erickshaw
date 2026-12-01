"""About 300 invented NID records (X2.6): the 200 demo NIDs 9990000000001 to 9990000000200 the
system has always used, plus 100 with 10, 13 and 17-digit NIDs. Bangla and English names, parents,
dates of birth, and addresses across the Dhaka South wards. Deterministic and safe to repeat.

Every person here is invented: names and addresses are combined from lists, never copied."""

import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand

from records.models import NidRecord

MEN = [("রহিম", "Rahim"), ("করিম", "Karim"), ("জামাল", "Jamal"), ("কামাল", "Kamal"),
       ("সুমন", "Sumon"), ("আলম", "Alam"), ("হাসান", "Hasan"), ("বাবুল", "Babul"),
       ("নাসির", "Nasir"), ("রফিক", "Rafiq"), ("মাহমুদ", "Mahmud"), ("শফিক", "Shafiq"),
       ("জসিম", "Jasim"), ("মিজান", "Mizan"), ("সোহেল", "Sohel"), ("রাসেল", "Rasel"),
       ("আরিফ", "Arif"), ("তারেক", "Tarek"), ("মনির", "Monir"), ("ফারুক", "Faruk")]  # fmt: skip
WOMEN = [("রহিমা", "Rahima"), ("ফাতেমা", "Fatema"), ("সালমা", "Salma"), ("নাসরিন", "Nasrin"),
         ("শিউলি", "Shiuli"), ("রুমা", "Ruma"), ("শাহানা", "Shahana"), ("লায়লা", "Laila"),
         ("পারভীন", "Parvin"), ("মর্জিনা", "Morjina"), ("তাসলিমা", "Taslima"), ("নাজমা", "Nazma"),
         ("রোকসানা", "Roksana"), ("শারমিন", "Sharmin"), ("সুমাইয়া", "Sumaiya"), ("জান্নাত", "Jannat"),
         ("আয়েশা", "Ayesha"), ("মাহফুজা", "Mahfuza"), ("কুলসুম", "Kulsum"), ("হালিমা", "Halima")]  # fmt: skip
FAMILY = [("উদ্দিন", "Uddin"), ("মিয়া", "Mia"), ("হোসেন", "Hossain"), ("আহমেদ", "Ahmed"),
          ("খান", "Khan"), ("শেখ", "Sheikh"), ("চৌধুরী", "Chowdhury"), ("সরকার", "Sarker"),
          ("ইসলাম", "Islam"), ("রহমান", "Rahman"), ("হক", "Haque"), ("আলী", "Ali"),
          ("মোল্লা", "Molla"), ("ভূঁইয়া", "Bhuiyan"), ("তালুকদার", "Talukder"), ("প্রামানিক", "Pramanik")]  # fmt: skip
# areas of Dhaka South with a ward number and post code (invented combinations for demo data)
AREAS = [("লালবাগ", 26, "১২১১"), ("চকবাজার", 30, "১২১১"), ("বংশাল", 33, "১১০০"),
         ("কোতোয়ালী", 36, "১১০০"), ("সূত্রাপুর", 43, "১১০০"), ("ওয়ারী", 41, "১২০৩"),
         ("গেন্ডারিয়া", 45, "১২০৪"), ("যাত্রাবাড়ী", 48, "১২০৪"), ("শ্যামপুর", 53, "১২০৪"),
         ("কদমতলী", 59, "১৩৬২"), ("ডেমরা", 65, "১৩৬০"), ("খিলগাঁও", 2, "১২১৯"),
         ("সবুজবাগ", 5, "১২১৪"), ("মুগদা", 7, "১২১৪"), ("মতিঝিল", 9, "১০০০"),
         ("শাহজাহানপুর", 11, "১২১৭"), ("পল্টন", 12, "১০০০"), ("ধানমন্ডি", 15, "১২০৫"),
         ("কলাবাগান", 16, "১২০৫"), ("নিউ মার্কেট", 18, "১২০৫"), ("রমনা", 19, "১২১৭"),
         ("শাহবাগ", 20, "১০০০"), ("হাজারীবাগ", 22, "১২০৯"), ("কামরাঙ্গীরচর", 56, "১২১১")]  # fmt: skip
ROADS = ["বাড়ি", "হোল্ডিং", "বাসা"]
VILLAGES = [("চরপাড়া", "সদর", "ময়মনসিংহ"), ("দক্ষিণ কান্দি", "শিবচর", "মাদারীপুর"),
            ("পূর্ব নয়াপাড়া", "মুন্সীগঞ্জ সদর", "মুন্সীগঞ্জ"), ("উত্তর বাড্ডা", "নবাবগঞ্জ", "ঢাকা"),
            ("রামপুর", "দাউদকান্দি", "কুমিল্লা"), ("বালুচর", "সিরাজদিখান", "মুন্সীগঞ্জ"),
            ("কালিকাপুর", "ভোলা সদর", "ভোলা"), ("মধুপুর", "মধুপুর", "টাঙ্গাইল"),
            ("চান্দিনা", "চান্দিনা", "কুমিল্লা"), ("হরিণাকুণ্ডু", "হরিণাকুণ্ডু", "ঝিনাইদহ"),
            ("নন্দীগ্রাম", "নন্দীগ্রাম", "বগুড়া"), ("ফরিদপুর সদর", "সদর", "ফরিদপুর")]  # fmt: skip
DEMO = 200  # the 999… NIDs the system's demos and tests already use
EXTRA = 100
_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def bn(n: object) -> str:
    return str(n).translate(_BN)


def _extra_nid(rng: random.Random, i: int) -> str:
    """An invented NID of 10, 13 or 17 digits (never starting with 0 or 999)."""
    length = (10, 13, 17)[i % 3]
    first = str(rng.randint(1, 8))
    return first + "".join(str(rng.randint(0, 9)) for _ in range(length - 1))


def _person(rng: random.Random, i: int) -> dict:
    male = i % 2 == 1
    fam_bn, fam_en = FAMILY[rng.randrange(len(FAMILY))]
    first_bn, first_en = (MEN if male else WOMEN)[rng.randrange(20)]
    dad_bn, dad_en = MEN[rng.randrange(20)]
    mum_bn, mum_en = WOMEN[rng.randrange(20)]
    area, ward, post = AREAS[rng.randrange(len(AREAS))]
    village, upazila, district = VILLAGES[rng.randrange(len(VILLAGES))]
    house = rng.randint(1, 180)
    road = rng.randint(1, 30)
    return {
        "name_bn": f"{first_bn} {fam_bn}",
        "name_en": f"{first_en} {fam_en}",
        "father_name_bn": f"{dad_bn} {fam_bn}",
        "father_name_en": f"{dad_en} {fam_en}",
        "mother_name_bn": f"{mum_bn} বেগম",
        "mother_name_en": f"{mum_en} Begum",
        "date_of_birth": date(1955, 1, 1) + timedelta(days=rng.randint(0, 17_500)),
        "gender": "MALE" if male else "FEMALE",
        "present_address": (
            f"{ROADS[house % 3]} {bn(house)}, রোড {bn(road)}, {area}, "
            f"ওয়ার্ড {bn(ward)}, ঢাকা-{post}"
        ),
        "permanent_address": f"গ্রাম: {village}, উপজেলা: {upazila}, জেলা: {district}",
    }


def _demo_identity(i: int) -> dict:
    """The names, parents and date of birth the 200 demo NIDs have always had (R3.3), so demo
    persons already entered in the main system still verify; only their addresses are new."""
    fam_bn, fam_en = FAMILY[i % 8]
    first_bn, first_en = (MEN if i % 2 else WOMEN)[i % 10]
    dad_bn, dad_en = MEN[(i * 3) % 10]
    mum_bn, mum_en = WOMEN[(i * 7) % 10]
    return {
        "name_bn": f"{first_bn} {fam_bn}",
        "name_en": f"{first_en} {fam_en}",
        "father_name_bn": f"{dad_bn} {fam_bn}",
        "father_name_en": f"{dad_en} {fam_en}",
        "mother_name_bn": f"{mum_bn} বেগম",
        "mother_name_en": f"{mum_en} Begum",
        "date_of_birth": date(1960, 1, 1) + timedelta(days=i * 97),
        "gender": "MALE" if i % 2 else "FEMALE",
    }


class Command(BaseCommand):
    help = "Create (or refresh) about 300 invented NID records. Safe to repeat."

    def handle(self, *args, **options) -> None:
        rng = random.Random(2606)  # the same records on every run
        for i in range(1, DEMO + 1):
            values = {**_person(rng, i), **_demo_identity(i)}
            values["status"] = "BLOCKED" if i % 50 == 0 else "ACTIVE"
            NidRecord.objects.update_or_create(nid=f"999{i:010d}", defaults=values)
        made = 0
        while made < EXTRA:
            nid = _extra_nid(rng, made)
            values = _person(rng, made)
            values["status"] = "BLOCKED" if made % 40 == 39 else "ACTIVE"
            if nid.startswith("999") or NidRecord.objects.filter(nid=nid).exclude(
                name_en=values["name_en"]
            ).exists():
                continue
            NidRecord.objects.update_or_create(nid=nid, defaults=values)
            made += 1
        self.stdout.write(
            f"seed_records: {DEMO + EXTRA} invented records "
            f"({DEMO} demo NIDs 9990000000001-999{DEMO:010d}, {EXTRA} with 10, 13 and 17 digits)"
        )
