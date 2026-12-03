"""Invented, realistic data for the manufacturer module's tests (rule 20)."""

import uuid
from datetime import timedelta
from typing import Any

from django.utils import timezone

from apps.core.models import File
from apps.manufacturing import services
from apps.workflow import licence_apps, required_documents


def make_file(user: Any, purpose: str = "APPLICATION_DOC", name: str = "paper.pdf") -> File:
    return File.objects.create(
        object_key=f"t/{uuid.uuid4()}.pdf",
        original_name=name,
        mime_type="application/pdf",
        size_bytes=10,
        sha256="0" * 64,
        purpose=purpose,
        uploaded_by=user,
    )


def make_speedometer(actor: Any, **values: Any) -> Any:
    today = timezone.localdate()
    data = {
        "maker": "মেঘনা ইনস্ট্রুমেন্টস",
        "model_name": "MSI-25",
        "buet_approval_no": f"BUET/ME/{uuid.uuid4().hex[:6]}",
        "buet_approved_on": today - timedelta(days=100),
        "valid_until": today + timedelta(days=265),
        "certificate": make_file(actor, "SPEEDOMETER_CERT", "buet.pdf"),
        **values,
    }
    return services.create_speedometer(actor=actor, values=data)


def company() -> dict[str, Any]:
    return {
        "name_bn": "পদ্মা ই-ভেহিকল লিমিটেড",
        "name_en": "Padma E-Vehicle Limited",
        "trade_licence_no": "TRAD/DSCC/045211/2025",
        "tin_no": "512874369021",
        "bin_no": "003251478-0203",
        "rjsc_no": "C-184523/2023",
        "address": "৪২ নবাবপুর রোড, ঢাকা ১১০০",
        "factory_address": "প্লট ১৮, শ্যামপুর শিল্প এলাকা, ঢাকা ১২০৪",
        "factory_lat": 23.6851,
        "factory_lon": 90.4395,
        "contact_name": "তানভীর আহসান",
        "contact_mobile": "01712-458790",
        "contact_email": "info@padma-ev.example",
        "website": "padma-ev.example",
    }


def owners() -> dict[str, Any]:
    return {
        "people": [
            {"name": "তানভীর আহসান", "nid": "1987456321045", "mobile": "01712458790"},
            {"name": "সাবরিনা হক", "nid": "6012458793", "mobile": "+8801819001245"},
        ]
    }


def model(speedometer: Any, **changes: Any) -> dict[str, Any]:
    return {
        "model_name": "পদ্মা বাহন ২",
        "length_mm": 2700,
        "width_mm": 1100,
        "height_mm": 1750,
        "wheelbase_mm": 1900,
        "weight_kg": "210",
        "seats": 2,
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
        **changes,
    }


def sections(speedometer: Any) -> dict[str, Any]:
    return {"company": company(), "owners": owners(), "model": model(speedometer)}


def fill(actor: Any, app: Any, speedometer: Any) -> Any:
    return licence_apps.save_form(actor=actor, application=app, sections=sections(speedometer))


def attach_required(actor: Any, app: Any) -> None:
    wanted = [d.key for d in required_documents.documents_for(app.type) if d.required]
    licence_apps.attach_documents(
        actor=actor, application=app, documents={key: [make_file(actor).pk] for key in wanted}
    )
