"""Dev/demo only (X9.2): a small, realistic starter data set (``make seed-starter``).

About 20 vehicles in different states (each one an application walked through the real
workflow by ``workflow.simulation``), 10 drivers with licences (one of them a learner), two
manufacturers with models and chassis (some chassis sold with codes, written to a git-ignored
local file), garages (the demo garages that hold their licences are used: a garage exists only by
a licence), a committee, a few cases and fines, invoices paid and unpaid.

Idempotent: every part looks for what it made before (the NID, the chassis number, the committee
name, the case's vehicle) and skips it. The data is invented: NIDs of 10, 13 and 17 digits (no
999 prefix), Bangla names, ``01XXXXXXXXX`` mobiles. It refuses to run outside a development
build (``DEBUG`` and ``PAYMENT_MODE=mock``), like the other simulators (AGENTS.md rule 18).
"""

import secrets
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.core import pii
from apps.fleet import chassis_services
from apps.fleet import services as fleet_services
from apps.fleet.models import ApprovedModel, ChassisMaster, Manufacturer
from apps.iam.models import User
from apps.person import services as person_services
from apps.person.models import Person

SALE_CODES_FILE = "starter_sale_codes.local.txt"  # git-ignored (``*.local.txt``)

# (name_bn, name_en, father, mother, gender)
PEOPLE: list[tuple[str, str, str, str, str]] = [
    ("মোহাম্মদ রফিকুল ইসলাম", "MOHAMMAD RAFIQUL ISLAM", "আব্দুল করিম", "আমেনা বেগম", "MALE"),
    ("আব্দুল হালিম", "ABDUL HALIM", "আব্দুর রহমান", "রহিমা খাতুন", "MALE"),
    ("নূরজাহান বেগম", "NURJAHAN BEGUM", "মোহাম্মদ আলী", "সালেহা বেগম", "FEMALE"),
    ("শফিকুল আলম", "SHAFIQUL ALAM", "আবুল কালাম", "জরিনা বেগম", "MALE"),
    ("মাহবুবুর রহমান", "MAHBUBUR RAHMAN", "আব্দুল জব্বার", "ফাতেমা বেগম", "MALE"),
    ("জাহাঙ্গীর আলম", "JAHANGIR ALAM", "মোশারফ হোসেন", "রাবেয়া খাতুন", "MALE"),
    ("আনোয়ার হোসেন", "ANWAR HOSSAIN", "আব্দুল মান্নান", "হালিমা বেগম", "MALE"),
    ("কামরুল হাসান", "KAMRUL HASAN", "নজরুল ইসলাম", "মরিয়ম বেগম", "MALE"),
    ("সাইফুল ইসলাম", "SAIFUL ISLAM", "আবু তাহের", "নাসিমা আক্তার", "MALE"),
    ("ইকবাল হোসেন", "IQBAL HOSSAIN", "দেলোয়ার হোসেন", "সুফিয়া বেগম", "MALE"),
    ("মিজানুর রহমান", "MIZANUR RAHMAN", "আব্দুল খালেক", "মোমেনা বেগম", "MALE"),
    ("রেজাউল করিম", "REZAUL KARIM", "মোজাম্মেল হক", "আয়েশা বেগম", "MALE"),
    ("হাসান মাহমুদ", "HASAN MAHMUD", "আব্দুল লতিফ", "রোকেয়া বেগম", "MALE"),
    ("তারেক আজিজ", "TAREQ AZIZ", "আজিজুর রহমান", "শাহনাজ পারভীন", "MALE"),
    ("সোহেল রানা", "SOHEL RANA", "আব্দুস সালাম", "জুলেখা বেগম", "MALE"),
    ("ফারুক আহমেদ", "FARUQ AHMED", "আহমদ আলী", "খোদেজা বেগম", "MALE"),
    ("বেলাল উদ্দিন", "BELAL UDDIN", "জসিম উদ্দিন", "আছিয়া খাতুন", "MALE"),
    ("সালমা আক্তার", "SALMA AKTER", "আব্দুল বারী", "নুরুন্নাহার", "FEMALE"),
    ("আজাদ হোসেন", "AZAD HOSSAIN", "মনির হোসেন", "শিউলি বেগম", "MALE"),
    ("নাসির উদ্দিন", "NASIR UDDIN", "কফিল উদ্দিন", "লাইলী বেগম", "MALE"),
    ("মাসুদ পারভেজ", "MASUD PARVEZ", "আব্দুল গনি", "পারুল বেগম", "MALE"),
    ("শাহিন আলম", "SHAHIN ALAM", "সিরাজুল ইসলাম", "মাজেদা বেগম", "MALE"),
    ("রুবেল মিয়া", "RUBEL MIA", "আলমগীর মিয়া", "কুলসুম বেগম", "MALE"),
    ("আলমগীর কবির", "ALAMGIR KABIR", "হুমায়ুন কবির", "নাজমা বেগম", "MALE"),
    ("ইমরান খান", "IMRAN KHAN", "আব্দুল কাদের", "শামসুন্নাহার", "MALE"),
    ("জসিম উদ্দিন", "JASIM UDDIN", "মকবুল হোসেন", "আমিনা খাতুন", "MALE"),
    ("মোস্তাফিজুর রহমান", "MOSTAFIZUR RAHMAN", "আব্দুল হামিদ", "সখিনা বেগম", "MALE"),
    ("হারুন অর রশীদ", "HARUN OR RASHID", "আব্দুর রশীদ", "ফিরোজা বেগম", "MALE"),
    ("দুলাল হোসেন", "DULAL HOSSAIN", "আব্দুল ওয়াহাব", "রহিমা বেগম", "MALE"),
    ("বাবুল মিয়া", "BABUL MIA", "ফজলুল হক", "আনোয়ারা বেগম", "MALE"),
]

# where each of the 20 vehicles' applications stops: the step code it waits at (None = to the end,
# collected). The first ones wait for the citizen, the later ones for the office.
STOPS: list[str | None] = [
    "FITNESS_FEE", "FITNESS_FEE", "BOOKING", "BOOKING", "INSPECTION", "INSPECTION",
    "REG_FEE", "REG_FEE", "VERIFICATION", "VERIFICATION", "VERIFICATION",
    "FINAL_APPROVAL", "FINAL_APPROVAL", "COLLECTION", "COLLECTION",
    None, None, None, None, None,
]  # fmt: skip


def starter_nid(index: int) -> str:
    """A fixed, invented NID: 10, 13 or 17 digits by turns, never a 999 prefix, never ending
    0000. The same index gives the same NID, so a second run finds the people it made."""
    length = (10, 13, 17)[index % 3]
    digits = f"{(index + 1) * 982_451_653_713 % 10**17:017d}"[-length:]
    nid = "1" + digits[1:]  # a leading 1: never 999, never a leading zero
    if nid.endswith("0000"):
        nid = nid[:-1] + "7"
    return nid


def starter_mobile(index: int) -> str:
    return f"0171{(2_340_000 + index * 37) % 10_000_000:07d}"


class Command(BaseCommand):
    help = "Load the starter data set: vehicles, drivers, makers, garages, committee, cases."

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG or settings.PAYMENT_MODE != "mock":
            raise CommandError("a development tool: it needs DEBUG=true and PAYMENT_MODE=mock")
        call_command("seed_fees", verbosity=0)
        call_command("seed_policies", verbosity=0)
        actor = self._admin()
        report: dict[str, int] = {}
        report["makers"] = self._makers(actor)
        report["vehicles"] = self._vehicles(actor)
        report["drivers"] = self._drivers(actor)
        report["committee"] = self._committee(actor)
        report["cases"] = self._cases(actor)
        for name, made in report.items():
            self.stdout.write(f"seed_starter: {name}: {made} made")
        self.stdout.write(self.style.SUCCESS("seed_starter: done (safe to run again)"))

    # ------------------------------------------------------------------ helpers

    def _admin(self) -> User:
        user = (
            User.objects.filter(
                is_active=True,
                user_type="STAFF",
                role_assignments__role__code__in=["dscc_admin", "super_admin"],
            )
            .order_by("email")
            .first()
        )
        if user is None:
            raise CommandError("no administrator: run `make seed-dev-users` or `make seed` first")
        return user

    def _person(self, actor: User, index: int, **extra: Any) -> Person:
        nid = starter_nid(index)
        found = Person.objects.filter(nid_hash=pii.nid_hash(nid)).first()
        if found is not None:
            return found
        name_bn, name_en, father, mother, gender = PEOPLE[index % len(PEOPLE)]
        return person_services.create_person(
            actor=actor,
            name_bn=name_bn,
            name_en=name_en,
            father_name=father,
            mother_name=mother,
            date_of_birth=date(1975 + index % 20, 1 + index % 12, 1 + (index * 3) % 27),
            gender=gender,
            nid=nid,
            mobile=starter_mobile(index),
            present_address=f"{10 + index}/{1 + index % 5} ধোলাইখাল রোড, ওয়ার্ড {1 + index % 9}, ঢাকা",
            permanent_address="গ্রাম: শ্রীপুর, থানা: কালীগঞ্জ, জেলা: গাজীপুর",
            **extra,
        )

    # ------------------------------------------------------------------ manufacturers

    def _makers(self, actor: User) -> int:
        made = 0
        today = date.today()
        specs = (
            ("STAR1", "ঢাকা ইলেকট্রিক মোটরস", "Dhaka Electric Motors", "ESR-4", 4),
            ("STAR2", "পদ্মা ই-মোবিলিটি", "Padma E-Mobility", "PEM-4", 4),
        )
        sale_lines: list[str] = []
        for code, name_bn, name_en, model_name, seats in specs:
            maker = Manufacturer.objects.filter(code=code).first()
            if maker is None:
                maker = fleet_services.create_manufacturer(
                    actor=actor,
                    code=code,
                    name_bn=name_bn,
                    name_en=name_en,
                    licence_no=f"L-{code}",
                    licence_valid_to=today + timedelta(days=3650),
                )
                made += 1
            model = ApprovedModel.objects.filter(manufacturer=maker, model_name=model_name).first()
            if model is None:
                model = fleet_services.create_model(
                    actor=actor,
                    manufacturer_id=maker.pk,
                    model_name=model_name,
                    passenger_capacity=seats,
                )
            # a stock of unsold-to-nobody chassis, some of them sold with a code
            for n in range(1, 6):
                chassis_no = f"{code}-STK-{n:03d}"
                if ChassisMaster.objects.filter(
                    chassis_no=fleet_services.normalise_serial(chassis_no)
                ).exists():
                    continue
                chassis = chassis_services.create_chassis(
                    actor=actor,
                    manufacturer_id=maker.pk,
                    chassis_no=chassis_no,
                    motor_no=f"{code}-MTR-{n:03d}",
                    model=model.model_name,
                    seat_capacity=model.passenger_capacity,
                )
                if n <= 2:
                    sale = f"{secrets.randbelow(10**8):08d}"
                    chassis_services.set_sale(actor=actor, chassis=chassis, sale_code=sale)
                    sale_lines.append(f"{chassis_no}\t{sale}")
        if sale_lines:
            path = Path(settings.BASE_DIR) / SALE_CODES_FILE
            with path.open("a", encoding="utf-8") as fh:
                fh.write("\n".join(sale_lines) + "\n")
            self.stdout.write(f"seed_starter: sale codes written to {path.name} (git-ignored)")
        return made

    # ------------------------------------------------------------------ vehicles

    def _vehicles(self, actor: User) -> int:
        from apps.geo import licensing_view
        from apps.geo.models import Garage, Ward
        from apps.workflow import services, simulation
        from apps.workflow.tests import factories as f

        ward = (
            Ward.objects.filter(is_active=True, op_zone__isnull=False)
            .select_related("op_zone")
            .order_by("number")
            .first()
        )
        approved = Garage.objects.filter(status="APPROVED", is_active=True).order_by("created_at")
        ids = licensing_view.licensed_place_ids(approved)
        places = [g for g in approved if g.pk in ids]  # only a garage that holds a live licence
        if ward is None or ward.op_zone is None or not places:
            raise CommandError("no ward, zone or licensed garage: run `make seed` first")
        zone = ward.op_zone
        makers = list(Manufacturer.objects.filter(code__in=["STAR1", "STAR2"]).order_by("code"))
        made = 0
        for i, stop in enumerate(STOPS):
            maker = makers[i % len(makers)]
            model = ApprovedModel.objects.filter(manufacturer=maker).first()
            if model is None:
                raise CommandError(f"the maker {maker.code} has no model")
            chassis_no = f"{maker.code}-VEH-{i + 1:03d}"
            if ChassisMaster.objects.filter(
                chassis_no=fleet_services.normalise_serial(chassis_no)
            ).exists():
                continue
            with transaction.atomic():
                chassis = chassis_services.create_chassis(
                    actor=actor,
                    manufacturer_id=maker.pk,
                    chassis_no=chassis_no,
                    motor_no=f"{maker.code}-VMT-{i + 1:03d}",
                    model=model.model_name,
                    seat_capacity=model.passenger_capacity,
                )
                nid, mobile = starter_nid(100 + i), starter_mobile(100 + i)
                name_bn, name_en, *_ = PEOPLE[i % len(PEOPLE)]
                app = services.start_draft(
                    actor=actor, type="NEW", basic={"name_en": name_en, "mobile": mobile}
                )
                app = simulation.buy_form(app, actor)
                steps = {
                    "owner": f.owner_new(nid=nid, mobile=mobile, name_bn=name_bn, name_en=name_en),
                    "vehicle": {"mode": "new", "chassis_master_id": str(chassis.pk), "vehicle": {}},
                    "zone_garage": f.zone_garage(zone, garage=places[i % len(places)]),
                    "drivers": {"drivers": [{"shift": "DAY", "who": "owner"}]},
                    "documents": f.documents_full(),
                    "declaration": {"signed": True},
                }
                for step, data in steps.items():
                    app, _ = services.save_step(actor=actor, application=app, step=step, data=data)
                app = services.submit_application(actor=actor, application=app)
                simulation.run_to_end(
                    app,
                    payer=actor,
                    officer=actor,
                    stop_at=(stop,) if stop else (),
                )
            made += 1
        return made

    # ------------------------------------------------------------------ drivers

    def _drivers(self, actor: User) -> int:
        from apps.licensing import services as licensing
        from apps.licensing.models import Licence

        made = 0
        for n in range(10):
            person = self._person(actor, 200 + n, as_driver=True)
            kind = "LEARNER" if n == 9 else "DRIVING"
            if Licence.objects.filter(holder_person=person, kind=kind).exists():
                continue
            licensing.issue(actor=actor, kind=kind, holder_person=person)
            made += 1
        return made

    # ------------------------------------------------------------------ committee

    def _committee(self, actor: User) -> int:
        from apps.licensing import committees
        from apps.licensing.enums import CommitteePurpose
        from apps.licensing.models import Committee

        name_en = "Starter Model Approval Committee"
        if Committee.objects.filter(name_en=name_en).exists():
            return 0
        committees.save_committee(
            actor=actor,
            name_bn="স্টার্টার মডেল অনুমোদন কমিটি",
            name_en=name_en,
            purpose=CommitteePurpose.MODEL,
            is_active=True,
        )
        return 1

    # ------------------------------------------------------------------ cases and fines

    def _cases(self, actor: User) -> int:
        from apps.enforcement import services as enforcement
        from apps.enforcement.models import EnfCase, EnfOffenceType
        from apps.finance import invoices
        from apps.fleet.models import Vehicle
        from apps.police.models import PoliceDivision

        division = PoliceDivision.objects.order_by("sort_order", "code").first()
        offences = list(EnfOffenceType.objects.order_by("offence_code")[:3])
        vehicles = list(Vehicle.objects.filter(chassis_no__contains="VEH").order_by("chassis_no"))
        if division is None or not offences or not vehicles:
            return 0
        made = 0
        for n, vehicle in enumerate(vehicles[:4]):
            if EnfCase.objects.filter(subject_id=vehicle.pk).exists():
                continue
            case = enforcement.file_case(
                actor=actor,
                offence_code=offences[n % len(offences)].offence_code,
                subject_type="VEHICLE",
                subject_id=vehicle.pk,
                police_division_id=division.pk,
                request=None,
            )
            if n % 2 == 0 and case.fine_invoice is not None:  # two paid, two unpaid
                invoices.mock_pay(actor=actor, invoice_id=case.fine_invoice.pk)
            made += 1
        return made
