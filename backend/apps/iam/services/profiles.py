"""Staff profiles, postings and the signature (R2.1).

Two tiers (decision R2.1): a staff member edits only contact, address, emergency contact and own
photo; everything else (employee ID, joining date, blood group, NID, designation, office,
signature, postings) needs ``staff.manage_profiles``. The signature is never self-service.
"""

import io
from datetime import date, timedelta
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction

from apps.core import audit, links, pii, storage
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import File
from apps.core.permissions import user_has_permission

from .. import keycloak_admin
from ..enums import UserType
from ..models import Office, Posting, StaffProfile, User
from . import _common as c

SELF_USER_FIELDS = ("phone", "email")
SELF_PROFILE_FIELDS = ("emergency_contact_name", "emergency_contact_phone")
SELF_ADDRESS_FIELDS = (
    "present_area",
    "present_area_other_text",
    "present_ward",
    "present_address_line",
)
ADMIN_USER_FIELDS = ("designation_bn", "designation_en")
ADMIN_PROFILE_FIELDS = ("employee_id", "joining_date", "blood_group")
ADMIN_OTHER = ("nid", "posting_office_id")
SELF_FIELDS = (*SELF_USER_FIELDS, *SELF_PROFILE_FIELDS, *SELF_ADDRESS_FIELDS)
ADMIN_FIELDS = (*ADMIN_USER_FIELDS, *ADMIN_PROFILE_FIELDS, *ADMIN_OTHER)

SIGNATURE_MAX_BYTES = 500 * 1024
SIGNATURE_WIDTH = (200, 1600)
PHOTO_MAX_BYTES = 2 * 1024 * 1024
_AUDIT = (
    "employee_id",
    "joining_date",
    "blood_group",
    "emergency_contact_name",
    "emergency_contact_phone",
    "photo_file_id",
    "signature_file_id",
    "nid_encrypted",  # sealed by audit.snapshot: the audit viewer shows it in full (X2.1)
    "nid_last4",
    "present_area_id",
    "present_area_other_text",
    "present_ward_id",
    "present_ward_overridden",
    "present_op_zone_id",
    "present_address_line",
    "present_address",
)


def _can_manage(actor: User) -> bool:
    return user_has_permission(actor, "staff.manage_profiles")


def _staff(user: User) -> User:
    if user.user_type != UserType.STAFF:
        raise BusinessRuleError.from_code("USER_NOT_STAFF")
    return user


def profile_of(user: User) -> StaffProfile:
    """The user's profile, created empty on first use."""
    _staff(user)
    profile, _ = StaffProfile.objects.get_or_create(user=user)
    return profile


def _snap(user: User, profile: StaffProfile) -> dict[str, Any]:
    return {
        **audit.snapshot(profile, _AUDIT),
        "phone": user.phone,
        "email": user.email,
        "designation_bn": user.designation_bn,
        "designation_en": user.designation_en,
        "posting_office_id": str(user.posting_office_id or ""),
    }


def _change_email(user: User, email: str) -> None:
    email = email.strip().lower()
    if email == user.email:
        return
    if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
        raise ConflictError.from_code("EMAIL_EXISTS")
    if user.keycloak_sub:
        c.keycloak(keycloak_admin.change_email, user.keycloak_sub, email)
        # the new address must be confirmed through Keycloak's verify-email link
        c.keycloak(
            keycloak_admin.execute_actions_email,
            user.keycloak_sub,
            ["VERIFY_EMAIL"],
            client_id=settings.KEYCLOAK_OFFICER_CLIENT_ID,
            redirect_uri=f"{links.officer_base()}/officer/",
        )
    user.email = email


def update_profile(
    *, actor: User, user: User, changes: dict[str, Any], request: Any = None
) -> StaffProfile:
    """Apply ``changes``. Someone without ``staff.manage_profiles`` may send only ``SELF_FIELDS``
    and only for themselves; anything else is refused with ``STAFF_FIELD_FORBIDDEN``."""
    _staff(user)
    manager = _can_manage(actor)
    if not manager:
        own = actor.pk == user.pk and user_has_permission(actor, "staff.edit_own_profile")
        if not own or set(changes) - set(SELF_FIELDS):
            raise BusinessRuleError.from_code("STAFF_FIELD_FORBIDDEN")
    c.assert_can_manage_user(actor, user)  # W1.1: a manager acts inside their own organisation
    unknown = set(changes) - set(SELF_FIELDS) - set(ADMIN_FIELDS)
    if unknown:
        raise BusinessRuleError.from_code("STAFF_FIELD_FORBIDDEN")
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        profile = profile_of(locked)
        before = _snap(locked, profile)
        if "email" in changes:
            _change_email(locked, changes["email"])
        for name in ("phone", *ADMIN_USER_FIELDS):
            if name in changes:
                setattr(locked, name, changes[name])
        if "posting_office_id" in changes:
            locked.posting_office = c_office(changes["posting_office_id"])
        for name in (*SELF_PROFILE_FIELDS, *ADMIN_PROFILE_FIELDS):
            if name in changes:
                setattr(profile, name, changes[name])
        if "nid" in changes:
            _set_nid(profile, changes["nid"])
        if any(k in changes for k in SELF_ADDRESS_FIELDS):
            _set_address(profile, changes)
        locked.save()
        try:
            profile.stamp(actor)
            profile.save()
        except IntegrityError as exc:
            raise ConflictError.from_code("EMPLOYEE_ID_EXISTS") from exc
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.staff_profile",
            entity_id=locked.pk,
            before=before,
            after=_snap(locked, profile),
            request=request,
        )
    return profile


def c_office(office_id: Any) -> Office | None:
    if office_id in (None, ""):
        return None
    office = Office.objects.filter(pk=office_id, is_active=True).first()
    if office is None:
        raise BusinessRuleError("OFFICE_NOT_FOUND", "অফিসটি পাওয়া যায়নি।", "Office not found.")
    return office


def _set_nid(profile: StaffProfile, nid: str | None) -> None:
    if not nid:
        profile.nid_hash, profile.nid_encrypted, profile.nid_last4 = None, None, ""
        return
    normalised = pii.validate_nid(nid)
    digest = pii.nid_hash(normalised)
    if StaffProfile.objects.filter(nid_hash=digest).exclude(pk=profile.pk).exists():
        raise ConflictError.from_code("STAFF_NID_EXISTS")
    profile.nid_hash = digest
    profile.nid_encrypted = pii.encrypt(normalised)
    profile.nid_last4 = normalised[-4:]


def _set_address(profile: StaffProfile, changes: dict[str, Any]) -> None:
    from apps.geo import address as geo_address  # lazy: iam sits below geo in the layering

    def pick(key: str) -> Any:
        if f"present_{key}" in changes:
            return changes[f"present_{key}"]
        return getattr(profile, f"present_{key}" + ("_id" if key in ("area", "ward") else ""))

    resolved = geo_address.resolve_address(
        area_id=getattr(pick("area"), "pk", pick("area")),
        area_other_text=pick("area_other_text") or "",
        ward_id=getattr(pick("ward"), "pk", pick("ward")),
        address_line=pick("address_line") or "",
    )
    profile.present_area = resolved.area
    profile.present_area_other_text = resolved.area_other_text
    profile.present_ward = resolved.ward
    profile.present_ward_overridden = resolved.ward_overridden
    profile.present_op_zone = resolved.op_zone
    profile.present_address_line = resolved.address_line
    profile.present_address = resolved.text


# ------------------------------------------------------------------ files


def _file(file_id: Any, purpose: str, actor: User) -> File:
    file = File.objects.filter(pk=file_id, purpose=purpose).first()
    if file is None or (file.uploaded_by_id != actor.pk and not _can_manage(actor)):
        raise BusinessRuleError.from_code("FILE_NOT_FOUND")
    return file


def set_photo(*, actor: User, user: User, file_id: Any, request: Any = None) -> StaffProfile:
    """Own photo (self-service) or anyone's (``staff.manage_profiles``)."""
    _staff(user)
    c.assert_can_manage_user(actor, user)
    if actor.pk != user.pk and not _can_manage(actor):
        raise BusinessRuleError.from_code("STAFF_FIELD_FORBIDDEN")
    file = _file(file_id, FilePurpose.STAFF_PHOTO, actor)
    if file.mime_type not in ("image/jpeg", "image/png") or file.size_bytes > PHOTO_MAX_BYTES:
        raise BusinessRuleError.from_code("PHOTO_INVALID")
    return _set_file(actor, user, "photo_file", file, request)


def set_signature(*, actor: User, user: User, file_id: Any, request: Any = None) -> StaffProfile:
    """Admin only: a PNG, at most 500 KB, 200-1600 px wide (it prints on legal documents)."""
    if not _can_manage(actor):
        raise BusinessRuleError.from_code("STAFF_FIELD_FORBIDDEN")
    _staff(user)
    c.assert_can_manage_user(actor, user)
    file = _file(file_id, FilePurpose.STAFF_SIGNATURE, actor)
    if file.mime_type != "image/png" or file.size_bytes > SIGNATURE_MAX_BYTES:
        raise BusinessRuleError.from_code("SIGNATURE_INVALID")
    if not _width_ok(file):
        raise BusinessRuleError.from_code("SIGNATURE_INVALID")
    return _set_file(actor, user, "signature_file", file, request)


def _width_ok(file: File) -> bool:
    from PIL import Image

    try:
        limit = SIGNATURE_MAX_BYTES + 1
        data = storage.read_object(file.object_key, max_bytes=limit)
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
    except Exception:  # unreadable / not an image
        return False
    return SIGNATURE_WIDTH[0] <= width <= SIGNATURE_WIDTH[1] and height > 0


def clear_signature(*, actor: User, user: User, request: Any = None) -> StaffProfile:
    from ..signatory import is_signatory

    if not _can_manage(actor):
        raise BusinessRuleError.from_code("STAFF_FIELD_FORBIDDEN")
    c.assert_can_manage_user(actor, user)
    if is_signatory(user):
        raise BusinessRuleError.from_code("SIGNATORY_IN_USE")
    return _set_file(actor, user, "signature_file", None, request)


def _set_file(actor: User, user: User, field: str, file: File | None, request: Any) -> StaffProfile:
    with transaction.atomic():
        profile = profile_of(user)
        before = _snap(user, profile)
        setattr(profile, field, file)
        profile.stamp(actor)
        profile.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.staff_profile",
            entity_id=user.pk,
            before=before,
            after=_snap(user, profile),
            request=request,
        )
    return profile


# ------------------------------------------------------------------ postings


def add_posting(
    *,
    actor: User,
    user: User,
    office_id: Any,
    from_date: date,
    designation_bn: str = "",
    designation_en: str = "",
    to_date: date | None = None,
    order_no: str = "",
    request: Any = None,
) -> Posting:
    """Record a posting. An open posting that started earlier is closed the day before; when the
    new one is open the user's office and designation follow it. History is never edited."""
    if not _can_manage(actor):
        raise BusinessRuleError.from_code("STAFF_FIELD_FORBIDDEN")
    _staff(user)
    c.assert_can_manage_user(actor, user)
    if to_date is not None and to_date < from_date:
        raise BusinessRuleError.from_code("POSTING_DATES_INVALID")
    office = c_office(office_id)
    if office is None:
        raise BusinessRuleError("OFFICE_NOT_FOUND", "অফিসটি পাওয়া যায়নি।", "Office not found.")
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        if to_date is None:
            for open_one in Posting.objects.select_for_update().filter(
                user=locked, to_date__isnull=True, from_date__lt=from_date
            ):
                open_one.to_date = from_date - timedelta(days=1)
                open_one.stamp(actor)
                open_one.save()
        posting = Posting(
            user=locked,
            office=office,
            designation_bn=designation_bn,
            designation_en=designation_en,
            from_date=from_date,
            to_date=to_date,
            order_no=order_no,
        )
        posting.stamp(actor)
        posting.save()
        if to_date is None:
            locked.posting_office = office
            if designation_bn or designation_en:
                locked.designation_bn, locked.designation_en = designation_bn, designation_en
            locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="iam.posting",
            entity_id=posting.pk,
            after=audit.snapshot(posting),
            request=request,
        )
    return posting
