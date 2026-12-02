"""The signatory setting (R2.1): whose signature and title print on plates, cards and Mushak-6.3.

Stored in ``core_setting`` (group ``signatory``). R4.2, R5.2 and R5.3 read it through
``resolve(kind)``; a user is only accepted when they have a signature uploaded.
"""

from typing import Any

from apps.core import audit, city, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from .enums import UserType
from .models import User

GROUP = "signatory"
KINDS = {
    "plate": "PLATE_SIGNATORY_USER",
    "card": "CARD_SIGNATORY_USER",
    "mushak": "MUSHAK_SIGNATORY_USER",
    "licence": "LICENCE_SIGNATORY_USER",  # audit X3: whose signature licences carry
}
TITLE_BN = "SIGNATORY_TITLE_BN"
TITLE_EN = "SIGNATORY_TITLE_EN"
OFFICE_BN = "SIGNATORY_OFFICE_BN"
OFFICE_EN = "SIGNATORY_OFFICE_EN"
DEFAULTS: dict[str, Any] = {
    TITLE_BN: "প্রধান রাজস্ব কর্মকর্তা",
    TITLE_EN: "Chief Revenue Officer",
}  # the office defaults to the city's name (``_get``, X2.5)


def _get(code: str) -> Any:
    row = settings_store.row(code)
    if row is not None and "v" in row.value:
        return row.value["v"]
    if code in (OFFICE_BN, OFFICE_EN):
        c = city.get_city()
        return c.name_bn if code == OFFICE_BN else c.name_en
    return DEFAULTS.get(code)


def is_signatory(user: User) -> bool:
    return any(_get(code) == str(user.pk) for code in KINDS.values())


def current() -> dict[str, Any]:
    """The whole setting with each chosen user's name, designation and signature file id."""
    out: dict[str, Any] = {
        "title_bn": _get(TITLE_BN),
        "title_en": _get(TITLE_EN),
        "office_bn": _get(OFFICE_BN),
        "office_en": _get(OFFICE_EN),
    }
    for kind, code in KINDS.items():
        out[kind] = _describe(_get(code))
    return out


def _describe(user_id: Any) -> dict[str, Any] | None:
    if not user_id:
        return None
    user = User.objects.select_related("staff_profile").filter(pk=user_id).first()
    if user is None:
        return None
    profile = getattr(user, "staff_profile", None)
    return {
        "user_id": str(user.pk),
        "name_bn": user.full_name_bn,
        "name_en": user.full_name_en,
        "designation_bn": user.designation_bn,
        "designation_en": user.designation_en,
        "signature_file": str(profile.signature_file_id)
        if profile and profile.signature_file_id
        else None,
    }


def resolve(kind: str) -> dict[str, Any] | None:
    """What a printed document needs for ``kind`` (one of ``KINDS``)."""
    chosen = current()
    person = chosen.get(kind)
    if person is None:
        return None
    return {
        **person,
        "title_bn": chosen["title_bn"],
        "title_en": chosen["title_en"],
        "office_bn": chosen["office_bn"],
        "office_en": chosen["office_en"],
    }


def save(*, actor: User, data: dict[str, Any], request: Any = None) -> dict[str, Any]:
    """Update the setting (only the keys sent). Chosen users must be staff with a signature."""
    before = current()
    for kind, code in KINDS.items():
        if kind not in data:
            continue
        user_id = data[kind]
        if user_id:
            user = User.objects.select_related("staff_profile").filter(pk=user_id).first()
            profile = getattr(user, "staff_profile", None) if user else None
            if (
                user is None
                or user.user_type != UserType.STAFF
                or profile is None
                or not profile.signature_file_id
            ):
                raise BusinessRuleError.from_code("SIGNATORY_NO_SIGNATURE")
        settings_store.save_current(
            code,
            {"v": str(user_id) if user_id else None},
            group=GROUP,
            actor=actor,
            reason="Settings → Signatory",
        )
    for key, field in (
        (TITLE_BN, "title_bn"),
        (TITLE_EN, "title_en"),
        (OFFICE_BN, "office_bn"),
        (OFFICE_EN, "office_en"),
    ):
        if field in data:
            settings_store.save_current(
                key,
                {"v": str(data[field]).strip()},
                group=GROUP,
                actor=actor,
                reason="Settings → Signatory",
            )
    after = current()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="core.setting",
        entity_id=GROUP,
        before=before,
        after=after,
        request=request,
    )
    return after
