"""Stage 1: the committee, then each manufacturer through its licence application (documents round,
factory visit, model test, quota, fee, issue), then their chassis; the free ones get sale codes."""

from datetime import timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core.demo_data import kit
from apps.fleet import chassis_services
from apps.fleet import services as fleet_services
from apps.fleet.models import ApprovedModel, ChassisMaster, Manufacturer

QUOTA = 40  # model-licence places the demo committee grants each maker

MAKERS = (
    ("ঢাকা ইলেকট্রিক মোটরস লিমিটেড", "Dhaka Electric Motors Limited", "ঢাকা বাহন ৩"),
    ("পদ্মা ই-মোবিলিটি লিমিটেড", "Padma E-Mobility Limited", "পদ্মা বাহন ২"),
    ("মেঘনা অটো ইন্ডাস্ট্রিজ লিমিটেড", "Meghna Auto Industries Limited", "মেঘনা যান ৩"),
    ("যমুনা গ্রিন ভেহিকল লিমিটেড", "Jamuna Green Vehicle Limited", "যমুনা সবুজ ২"),
    ("সুরমা ট্রান্সপোর্ট টেক লিমিটেড", "Surma Transport Tech Limited", "সুরমা রথ ৩"),
)


def maker_name(index: int) -> tuple[str, str, str]:
    name_bn, name_en, model = MAKERS[index % len(MAKERS)]
    if index >= len(MAKERS):
        return f"{name_bn} {index + 1}", f"{name_en} {index + 1}", f"{model} {index + 1}"
    return name_bn, name_en, model


def login_email(index: int) -> str:
    return f"maker{index + 1}@{kit.EMAIL_DOMAIN}"


# ------------------------------------------------------------------ the committee


def seats(actor: Any, committee_users: dict[str, Any]) -> dict[str, Any]:
    """The active manufacturer committee's seats; made from the demo committee staff when none."""
    from apps.licensing import committees
    from apps.licensing.models import Committee

    committee = Committee.objects.filter(purpose="MANUFACTURER", is_active=True).first()
    if committee is None:
        committee = committees.save_committee(
            actor=actor,
            name_bn="ডেমো প্রস্তুতকারক লাইসেন্স কমিটি",
            name_en="Demo Manufacturer Licence Committee",
            purpose="MANUFACTURER",
            is_active=True,
        )
        for role, user in committee_users.items():
            committees.add_member(actor=actor, committee=committee, user_id=user.pk, role=role)
    sitting = committee.memberships.filter(to_at__isnull=True).select_related("user")
    out: dict[str, Any] = {m.role: m.user for m in sitting}
    if not {"CHAIR", "SECRETARY"} <= set(out):
        raise RuntimeError(f"the committee {committee.name_en} has no chair or member-secretary")
    out["members"] = [m.user for m in sitting]
    return out


def _decide(app: Any, seat: dict[str, Any], quota: int | None = None) -> None:
    from apps.licensing import committees
    from apps.licensing.models import CommitteeRound

    round_ = CommitteeRound.objects.filter(application=app).order_by("-number")[0]
    for user in seat["members"]:
        committees.vote(actor=user, round=round_, choice="APPROVE", remarks="")
    committees.decide(actor=seat["CHAIR"], round=round_, decision="APPROVE", quota=quota)
    app.refresh_from_db()


# ------------------------------------------------------------------ the manufacturer licence


def _speedometer(actor: Any, index: int) -> Any:
    from apps.manufacturing import services
    from apps.manufacturing.models import Speedometer

    number = f"BUET/ME/DEMO-{index + 1:03d}"
    found = Speedometer.objects.filter(buet_approval_no=number).first()
    if found is not None:
        return found
    today = timezone.localdate()
    return services.create_speedometer(
        actor=actor,
        values={
            "maker": "মেঘনা ইনস্ট্রুমেন্টস",
            "model_name": f"MSI-25-{index + 1}",
            "buet_approval_no": number,
            "buet_approved_on": today - timedelta(days=100),
            "valid_until": today + timedelta(days=900),
            "certificate": kit.placeholder(actor, "SPEEDOMETER_CERT", "buet", pdf=True),
        },
    )


def _sections(index: int, speedometer: Any) -> dict[str, Any]:
    name_bn, name_en, model_name = maker_name(index)
    owner = kit.identity(kit.MAKER_APPLICANTS + index)
    return {
        "company": {
            "name_bn": name_bn,
            "name_en": name_en,
            "trade_licence_no": f"TRAD/DSCC/{45000 + index:06d}/2026",
            "tin_no": f"{512874369000 + index}",
            "bin_no": f"003251{index:03d}-0203",
            "rjsc_no": f"C-{184500 + index}/2024",
            "address": f"{40 + index} নবাবপুর রোড, ঢাকা ১১০০",
            "factory_address": f"প্লট {18 + index}, শ্যামপুর শিল্প এলাকা, ঢাকা ১২০৪",
            "factory_lat": 23.6851,
            "factory_lon": 90.4395,
            "contact_name": owner.name_bn,
            "contact_mobile": owner.mobile,
            "contact_email": login_email(index),
            "website": f"maker{index + 1}.{kit.EMAIL_DOMAIN}",
        },
        "owners": {"people": [{"name": owner.name_bn, "nid": owner.nid, "mobile": owner.mobile}]},
        "model": {
            "model_name": model_name,
            "length_mm": 2700,
            "width_mm": 1100,
            "height_mm": 1750,
            "wheelbase_mm": 1900,
            "weight_kg": "210",
            "seats": 2 if index % 2 else 4,
            "motor_make": "Walton",
            "motor_model": "WM-650",
            "motor_power_w": 650,
            "controller": "48V 30A",
            "battery_type": "LITHIUM_ION",
            "battery_voltage_v": "48",
            "battery_capacity_ah": "100",
            "charger": "48V 15A",
            "brakes": "সামনে ড্রাম, পেছনে হাইড্রলিক ডিস্ক",
            "lights": "হেডলাইট, ব্রেক লাইট, ইন্ডিকেটর",
            "horn_db": "38",
            "speed_limiter_kmh": "25",
            "speedometer_id": str(speedometer.pk),
        },
    }


def submit_application(actor: Any, index: int) -> Any:
    """A manufacturer licence application, submitted (it waits for the document check)."""
    from apps.workflow import licence_apps

    applicant = kit.person(actor, kit.MAKER_APPLICANTS + index)
    app = licence_apps.create(actor=actor, type="MANUFACTURER_LICENCE", applicant=applicant)
    kit.pay_unpaid(actor, app)
    licence_apps.save_form(
        actor=actor, application=app, sections=_sections(index, _speedometer(actor, index))
    )
    app.refresh_from_db()
    kit.attach_required(actor, app)
    licence_apps.submit(actor=actor, application=app)
    app.refresh_from_db()
    return app


def licensed(actor: Any, index: int, seat: dict[str, Any]) -> bool:
    """One manufacturer from application to licence; False when it is there already."""
    from apps.licensing import committees
    from apps.licensing.models import CommitteeRound
    from apps.manufacturing import issue

    if Manufacturer.objects.filter(name_en=maker_name(index)[1]).exists():
        return False
    with transaction.atomic():
        app = submit_application(actor, index)
        kit.approve(actor, app, "VERIFICATION")
        _decide(app, seat)  # the documents round
        round_ = CommitteeRound.objects.filter(application=app).order_by("-number")[0]
        committees.schedule_visit(
            actor=seat["SECRETARY"], round=round_, day=timezone.localdate(), location="শ্যামপুর"
        )
        committees.record_visit(actor=seat["SECRETARY"], round=round_, status="DONE")
        app.refresh_from_db()
        for kind in ("FACTORY", "MODEL_TEST"):
            kit.run_checklist(seat["SECRETARY"], app, kind)
        _decide(app, seat, quota=QUOTA)  # after the visit
        kit.pay_unpaid(actor, app)
        if app.state == "AWAITING_ISSUE":
            issue.issue_licence(actor=actor, application=app)
    return True


# ------------------------------------------------------------------ chassis


def makers(count: int) -> list[Manufacturer]:
    names = [maker_name(i)[1] for i in range(count)]
    found = {m.name_en: m for m in Manufacturer.objects.filter(name_en__in=names)}
    return [found[n] for n in names]


def chassis(actor: Any, maker: Manufacturer, chassis_no: str) -> tuple[ChassisMaster, bool]:
    number = fleet_services.normalise_serial(chassis_no)
    found = ChassisMaster.objects.filter(chassis_no=number).first()
    if found is not None:
        return found, False
    model = ApprovedModel.objects.filter(manufacturer=maker).order_by("created_at").first()
    if model is None:
        raise RuntimeError(f"the maker {maker.name_en} has no approved model")
    made = chassis_services.create_chassis(
        actor=actor,
        manufacturer_id=maker.pk,
        chassis_no=chassis_no,
        motor_no=f"M-{chassis_no}",
        model=model.model_name,
        seat_capacity=model.passenger_capacity,
    )
    return made, True


def used_chassis_no(index: int) -> str:
    return f"DEMOCH{index + 1:04d}"


def stock(actor: Any, counts: kit.Counts) -> int:
    """``counts.chassis`` chassis spread over the makers: the first ``counts.vehicles`` are for the
    registrations, the rest stay free and carry sale codes."""
    made = 0
    firms = makers(counts.makers)
    for i in range(counts.chassis):
        row, new = chassis(actor, firms[i % len(firms)], used_chassis_no(i))
        made += new
        if i >= counts.vehicles and new:
            chassis_services.set_sale(
                actor=actor, chassis=row, sale_code=kit.sale_code(row.chassis_no)
            )
    return made
