"""``/mobile/vehicles/<id>/tags/`` (M7.1): an officer taps a vehicle's plate and its chassis chip.

The phone sends the address the tag showed; ``apps.tags`` judges it, exactly as on the web. This
module only adds what a phone screen needs: the steps with their words, the level reached by the
taps of the last minutes, and the inspection: a chassis tap by the inspector of an open inspection
of this vehicle is recorded in it (a mismatch there freezes the chassis, a roadside one alerts).
"""

from typing import Any

from django.core.cache import cache
from django.http import Http404
from rest_framework.exceptions import PermissionDenied

from apps.compliance.models import Inspection
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import user_has_permission
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration
from apps.tags import chips, keys, plates, simulator
from apps.tags.enums import BoundType, TagKind, TagStatus
from apps.tags.models import Tag

PERMISSION = "tags.verify"
RECORD_INSPECTION = "inspection.record"
FILE_CASE = "violation.record"
PLATE, CHASSIS = "plate", "chassis"
STEPS = (PLATE, CHASSIS)
TAPS = ("good", "replay", "other")
REMEMBER_SECONDS = 15 * 60

TITLES = {PLATE: ("প্লেট", "Plate"), CHASSIS: ("চেসিস চিপ", "Chassis chip")}
STATUS: dict[str, tuple[str, str, str]] = {
    "PASS": ("মিলেছে", "Matches", "green"),
    "FAIL": ("মেলেনি", "Does not match", "red"),
    "RETRY": ("আবার ছোঁয়ান", "Tap again", "amber"),
    "WAITING": ("যাচাই হয়নি", "Not checked", "grey"),
    "NONE": ("ট্যাগ নেই", "No tag", "grey"),
}
LEVELS: dict[str, tuple[str, str, str]] = {
    "FAILED": ("গরমিল পাওয়া গেছে", "A mismatch was found", "red"),
    "VEHICLE": ("প্লেট এই গাড়ির", "The plate belongs to this vehicle", "green"),
    "PLATE": (
        "প্লেট আসল; চেসিস চিপ যাচাই হয়নি",
        "The plate is genuine; the chassis chip was not checked",
        "green",
    ),
    "PLATE_NO_CHIP": (
        "প্লেট আসল; এই গাড়িতে চেসিস চিপ নেই",
        "The plate is genuine; this vehicle has no chassis chip",
        "green",
    ),
    "CHASSIS": (
        "চেসিস চিপ মিলেছে; প্লেট যাচাই হয়নি",
        "The chassis chip matches; the plate was not checked",
        "amber",
    ),
    "QR_ONLY": (
        "শুধু QR: প্লেট ও চিপ যাচাই হয়নি",
        "QR only: the plate and the chip were not checked",
        "grey",
    ),
}


def _named(code: str, words: tuple[str, str, str]) -> dict[str, str]:
    return {"code": code, "label_bn": words[0], "label_en": words[1], "colour": words[2]}


def _plate_of(vehicle: Any) -> Registration | None:
    """The vehicle's registration, when its plate carries a tag."""
    reg = Registration.objects.filter(vehicle=vehicle).order_by("-created_at").first()
    return reg if reg is not None and plates.is_smart(reg) else None


def _has_chip(vehicle: Any) -> bool:
    return vehicle.chassis_master_id is not None and chips.has_chip(vehicle.chassis_master_id)


def may_check(user: Any, vehicle: Any) -> bool:
    """Whether the profile offers the check: the right, and something to tap."""
    return user_has_permission(user, PERMISSION) and (
        _plate_of(vehicle) is not None or _has_chip(vehicle)
    )


def _vehicle(user: Any, pk: Any) -> Any:
    """The vehicle, through any page that shows it to this officer; otherwise not found."""
    if not user_has_permission(user, PERMISSION):
        raise PermissionDenied
    found = fleet_selectors.profile_vehicles(user).filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


def _key(user: Any, vehicle: Any) -> str:
    return f"mobile:tags:{user.pk}:{vehicle.pk}"


def _step(name: str, present: bool, result: dict[str, Any] | None) -> dict[str, Any]:
    code = result["code"] if result else ("WAITING" if present else "NONE")
    text = (result or {}).get("text") or ("", "")
    return {
        "key": name,
        "title_bn": TITLES[name][0],
        "title_en": TITLES[name][1],
        "status": _named(code, STATUS[code]),
        "can_tap": present,
        "text_bn": text[0],
        "text_en": text[1],
    }


def _level(done: dict[str, str], chip: bool) -> str:
    if "FAIL" in done.values():
        return "FAILED"
    plate_ok, chip_ok = done.get(PLATE) == "PASS", done.get(CHASSIS) == "PASS"
    if plate_ok:
        return "VEHICLE" if chip_ok else "PLATE" if chip else "PLATE_NO_CHIP"
    return "CHASSIS" if chip_ok else "QR_ONLY"


def _answer(
    user: Any,
    vehicle: Any,
    done: dict[str, str],
    now: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    reg, chip = _plate_of(vehicle), _has_chip(vehicle)
    shown = {name: {"code": code} for name, code in done.items()} | (now or {})
    latest = Registration.objects.filter(vehicle=vehicle).order_by("-created_at").first()
    level = _level(done, chip)
    return {
        "title_bn": latest.plate_no_bn if latest else vehicle.chassis_no,
        "title_en": latest.plate_no_en if latest else vehicle.chassis_no,
        "level": _named(level, LEVELS[level]),
        "steps": [
            _step(PLATE, reg is not None, shown.get(PLATE)),
            _step(CHASSIS, chip, shown.get(CHASSIS)),
        ],
        "simulator": keys.simulator_enabled(),
        "can_file_case": latest is not None and user_has_permission(user, FILE_CASE),
    }


def start(*, user: Any, pk: Any) -> dict[str, Any]:
    """The screen is opened: nothing has been checked yet."""
    vehicle = _vehicle(user, pk)
    cache.delete(_key(user, vehicle))
    return _answer(user, vehicle, {})


def _open_inspection(user: Any, vehicle: Any) -> Inspection | None:
    """The officer's own open inspection of this vehicle that still waits for its chip check."""
    if not user_has_permission(user, RECORD_INSPECTION):
        return None
    found = (
        Inspection.objects.filter(vehicle=vehicle, inspector=user, completed_at__isnull=True)
        .order_by("-inspected_at")
        .first()
    )
    if found is None or (found.verification or {}).get(chips.VERIFICATION_KEY):
        return None
    return found


def _judge(user: Any, vehicle: Any, step: str, url: str) -> dict[str, Any]:
    """What ``apps.tags`` says about one tap, as a step's status and words."""
    if step == PLATE:
        reg = _plate_of(vehicle)
        if reg is None:
            raise BusinessRuleError.from_code("PLATE_NOT_SMART")
        got = plates.check_registration(actor=user, registration=reg, nfc_url=url)
        recorded = False
    else:
        inspection = _open_inspection(user, vehicle)
        got = (
            chips.check_for_inspection(actor=user, inspection=inspection, url=url)
            if inspection is not None
            else chips.check_on_road(actor=user, vehicle=vehicle, url=url)
        )
        recorded = got["recorded"]
    code = "RETRY" if got["retry"] else "PASS" if got["ok"] else "FAIL"
    bn, en = got["reason_text"]["bn"], got["reason_text"]["en"]
    if recorded:
        note = (
            ("ফিটনেস পরিদর্শনে লেখা হয়েছে।", "Recorded in the fitness inspection.")
            if got["ok"]
            else (
                "ফিটনেস পরিদর্শনে লেখা হয়েছে; চেসিস স্থগিত করা হয়েছে।",
                "Recorded in the fitness inspection; the chassis is frozen.",
            )
        )
        bn = f"{bn}। {note[0]}" if bn else note[0]
        en = f"{en}. {note[1]}" if en else note[1]
    return {"code": code, "text": (bn, en)}


def tap(*, user: Any, pk: Any, step: str, url: str) -> dict[str, Any]:
    """One tap. A tap that proves nothing (the same one again, an unreadable address) changes
    neither the level nor what an earlier tap found."""
    vehicle = _vehicle(user, pk)
    result = _judge(user, vehicle, step, url)
    done: dict[str, str] = cache.get(_key(user, vehicle)) or {}
    if result["code"] != "RETRY":
        done = {**done, step: result["code"]}
        cache.set(_key(user, vehicle), done, REMEMBER_SECONDS)
    return _answer(user, vehicle, done, {step: result})


def simulate(*, user: Any, pk: Any, step: str, kind: str) -> str:
    """A test tap of this vehicle's simulated tag (or of another vehicle's), for the demo without
    chips. Refused unless ``TAG_SIMULATOR_ENABLED``, which production settings never allow."""
    simulator.require_enabled()
    vehicle = _vehicle(user, pk)
    tag_kind, bound_type, bound_id = (
        (TagKind.PLATE_NFC, BoundType.PLATE, getattr(_plate_of(vehicle), "pk", None))
        if step == PLATE
        else (TagKind.CHASSIS_CHIP, BoundType.CHASSIS, vehicle.chassis_master_id)
    )
    tags = Tag.objects.filter(
        kind=tag_kind,
        bound_type=bound_type,
        # a chassis chip stays INSTALLED until its vehicle is registered
        status__in=(TagStatus.BOUND, TagStatus.INSTALLED),
        batch__simulated=True,
    ).order_by("created_at")
    tag = (
        tags.exclude(bound_id=bound_id).first()
        if kind == "other"
        else tags.filter(bound_id=bound_id).first()
    )
    if tag is None:
        raise BusinessRuleError("NOT_FOUND", "পাওয়া যায়নি।", "Not found.", status=404)
    return simulator.tap(tag, bad="replay" if kind == "replay" else None)
