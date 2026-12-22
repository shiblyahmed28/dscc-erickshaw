"""File upload rules and access (docs/SECURITY.md §4): type by magic bytes, size limit, SHA-256."""

import hashlib
import logging
import re
from collections.abc import Callable
from typing import Any

import filetype
from django.conf import settings
from django.db.models import Q

from . import audit, storage
from .enums import AuditAction, FilePurpose
from .exceptions import BusinessRuleError
from .models import File
from .permissions import user_has_permission

logger = logging.getLogger(__name__)

# detected MIME -> extension used for the stored object (never the user's own extension)
ALLOWED_MIME = {
    "application/pdf": "pdf",
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
IMPORT_MIME = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
}
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


def max_bytes() -> int:
    return settings.FILE_MAX_MB * 1024 * 1024


def clean_name(name: str) -> str:
    """Display name: no path parts, no control characters, at most 255 characters."""
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    return _CONTROL_CHARS.sub("", base).strip()[:255] or "file"


def _looks_like_csv(data: bytes, name: str) -> bool:
    if not name.lower().endswith(".csv") or b"\x00" in data:
        return False
    try:
        data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    return True


def detect_type(data: bytes, name: str, purpose: str) -> tuple[str, str]:
    """(mime, extension) from the content itself, or BusinessRuleError FILE_TYPE_NOT_ALLOWED."""
    kind = filetype.guess(data)
    mime = kind.mime if kind else None
    if purpose == FilePurpose.CHECKLIST_PHOTO and not str(mime).startswith("image/"):
        raise BusinessRuleError.from_code("FILE_TYPE_NOT_ALLOWED", data={"detected": mime})
    if mime in ALLOWED_MIME:
        return mime, ALLOWED_MIME[mime]
    if purpose == FilePurpose.IMPORT:
        if mime in IMPORT_MIME:
            return mime, IMPORT_MIME[mime]
        if mime is None and _looks_like_csv(data, name):
            return "text/csv", "csv"
    raise BusinessRuleError.from_code("FILE_TYPE_NOT_ALLOWED", data={"detected": mime})


def upload(
    *, actor: Any, uploaded_file: Any, purpose: str, app: str = "core", request: Any = None
) -> File:
    """Validate and store an uploaded file; returns the saved ``core_file`` row."""
    limit = max_bytes()
    if uploaded_file.size == 0:
        raise BusinessRuleError.from_code("FILE_EMPTY")
    if uploaded_file.size > limit:
        raise BusinessRuleError.from_code("FILE_TOO_LARGE", max_mb=settings.FILE_MAX_MB)
    data = uploaded_file.read(limit + 1)
    if not data:
        raise BusinessRuleError.from_code("FILE_EMPTY")
    if len(data) > limit:
        raise BusinessRuleError.from_code("FILE_TOO_LARGE", max_mb=settings.FILE_MAX_MB)

    name = clean_name(uploaded_file.name or "")
    mime, extension = detect_type(data, name, purpose)
    return _store(
        actor=actor,
        data=data,
        name=name,
        mime=mime,
        extension=extension,
        purpose=purpose,
        app=app,
        request=request,
    )


def store_generated(
    *,
    actor: Any,
    data: bytes,
    name: str,
    purpose: str = FilePurpose.GENERATED_PDF,
    app: str = "core",
    request: Any = None,
) -> File:
    """Store a file the system itself produced (a PDF): same object store, hash and audit row as an
    upload, without the user-upload type whitelist (the caller made the bytes)."""
    if not data:
        raise BusinessRuleError.from_code("FILE_EMPTY")
    extension = "pdf" if data.startswith(b"%PDF-") else "bin"
    mime = "application/pdf" if extension == "pdf" else "application/octet-stream"
    return _store(
        actor=actor,
        data=data,
        name=clean_name(name),
        mime=mime,
        extension=extension,
        purpose=purpose,
        app=app,
        request=request,
    )


def _audit_created(record: File, actor: Any, request: Any) -> None:
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="core.file",
        entity_id=record.pk,
        # the display name is left out on purpose: file names often contain names or ID numbers
        after=audit.snapshot(
            record, ["object_key", "mime_type", "size_bytes", "sha256", "purpose", "uploaded_by"]
        ),
        request=request,
    )


def _store(
    *,
    actor: Any,
    data: bytes,
    name: str,
    mime: str,
    extension: str,
    purpose: str,
    app: str,
    request: Any,
) -> File:
    key = storage.build_object_key(app, extension)
    storage.put_object(key, data, mime)
    try:
        record = File(
            bucket=settings.S3_BUCKET,
            object_key=key,
            original_name=name,
            mime_type=mime,
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            purpose=purpose,
            uploaded_by=actor if getattr(actor, "pk", None) else None,
        )
        record.stamp(actor)
        record.save()
        _audit_created(record, actor, request)
    except Exception:
        try:
            storage.delete_object(key)  # do not leave an orphan object behind
        except Exception:
            logger.exception("could not remove orphan object %s", key)
        raise
    return record


def discard_objects(stored: list[File]) -> None:
    """Remove the objects of files whose transaction rolled back (X18 G-012). The ``core_file``
    rows went with the rollback; without this the objects stay in the bucket with no row."""
    for record in stored:
        try:
            storage.delete_object(record.object_key)
        except Exception:
            logger.exception("could not remove orphan object %s", record.object_key)


AccessRule = Callable[[Any, File], bool]
_access_rules: dict[str, AccessRule] = {}


def register_access_rule(purpose: str, rule: AccessRule) -> None:
    """A later app says who else may download files of one purpose (core never imports it)."""
    _access_rules[purpose] = rule


def can_access(user: Any, file: File) -> bool:
    """Who may download a file: its uploader, or staff who may read the audit log. Person documents
    are also readable by staff who may open the owner or driver lists, vehicle photos by staff who
    may open the vehicle list, application documents by staff who may open the applications list
    (later modules add theirs)."""
    if not getattr(user, "is_authenticated", False):
        return False
    if file.purpose == FilePurpose.REPORT_EXPORT:
        # never through the generic file route, not even for the requester or an auditor: only
        # /reports/exports/{id}/download/ checks the requester, the expiry and the dataset (W11.1)
        return False
    if file.uploaded_by_id == user.pk:
        return True
    if getattr(getattr(user, "organisation", None), "kind", None) == "MANUFACTURER":
        # a manufacturer's people never read DSCC's or the citizens' documents, whatever role they
        # were given: only their own uploads and the pictures of their own organisation's chassis
        from django.apps import apps

        return bool(
            file.purpose == FilePurpose.VEHICLE_PHOTO
            and apps.get_model("fleet", "ChassisPhoto")
            .objects.filter(
                file_id=file.pk, chassis__manufacturer__organisation_id=user.organisation_id
            )
            .exists()
        )
    if user_has_permission(user, "page.audit"):
        return True
    rule = _access_rules.get(str(file.purpose))
    if rule is not None and rule(user, file):
        return True
    if file.purpose in (FilePurpose.STAFF_PHOTO, FilePurpose.STAFF_SIGNATURE):
        # private bucket: the uploader (above), the staff member it belongs to, and the people who
        # manage staff profiles or the signatories (their previews show the signature)
        if user_has_permission(user, "staff.manage_profiles") or user_has_permission(
            user, "settings.signatory_manage"
        ):
            return True
        from django.apps import apps  # core never imports iam at module level

        profile = apps.get_model("iam", "StaffProfile")
        return bool(
            profile.objects.filter(user_id=user.pk)
            .filter(Q(photo_file_id=file.pk) | Q(signature_file_id=file.pk))
            .exists()
        )
    if file.purpose in (
        FilePurpose.PERSON_DOC,
        FilePurpose.VEHICLE_PHOTO,
        FilePurpose.APPLICATION_DOC,
    ) and user_has_permission(user, "document.view"):
        return True  # R2.3 (R-D40): every staff role, any zone; citizens only reach their own
    if file.purpose == FilePurpose.PERSON_DOC:
        return user_has_permission(user, "page.owners") or user_has_permission(user, "page.drivers")
    if file.purpose == FilePurpose.VEHICLE_PHOTO:
        return user_has_permission(user, "page.vehicles")
    if file.purpose == FilePurpose.APPLICATION_DOC:
        return user_has_permission(user, "page.applications") or user_has_permission(
            user, "page.approvals"
        )
    return False
