"""Pictures of people: normalised when they are attached, read safely when a document prints them.

One shared helper for every document that shows a person's photo or signature (X17, ADR-X117): the
registration card, the Blue Book and the licence cards.

* ``normalise_stored`` — a PHOTO or SIGNATURE upload is decoded, turned upright by its EXIF
  orientation, stripped of EXIF, converted to RGB, fitted within 1200 x 1500 px and stored as a
  JPEG of quality 85 (normally under 400 KB). The ``core_file`` row keeps its id, so every
  reference stays valid. The original is kept only when the setting ``KEEP_ORIGINAL_UPLOADS`` is on.
* ``embed_jpeg_uri`` — what a printed document embeds: the bytes are read with a hard limit (a read
  that hits it is an error, never a silent cut), must decode as an image, and are cropped from the
  centre to the box the document prints them in and re-encoded as JPEG.
"""

import hashlib
import io
import logging
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from django.core.cache import cache
from django.db import transaction

from . import audit, settings_store, storage
from .enums import AuditAction
from .exceptions import BusinessRuleError
from .models import File

logger = logging.getLogger(__name__)

MAX_SIDE = (1200, 1500)  # width, height a stored photo is fitted within
JPEG_QUALITY = 85
MAX_READ_BYTES = 8 * 1024 * 1024  # a stored picture is never larger than the upload limit (5 MB)
MAX_PIXELS = 40_000_000  # a picture with more pixels is not decoded (memory)
IMAGE_MIMES = ("image/jpeg", "image/png", "image/webp")


class PhotoUnreadable(Exception):
    """The stored picture is cut off, too large to read or not an image."""


class PhotoMissing(PhotoUnreadable):
    """The stored object could not be fetched at all (missing, or the store is down)."""


class PhotoStoreDown(PhotoMissing):
    """The file store does not answer: nothing is known about the picture itself."""


STORE_DOWN = "PHOTO_STORE_UNAVAILABLE"


def _fetch_error(exc: Exception) -> PhotoMissing:
    """A missing object, or a store that does not answer (the officer must not be told to upload
    a new photo then: trying again later is enough)."""
    from botocore.exceptions import BotoCoreError, ClientError

    if isinstance(exc, ClientError):
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        down = isinstance(status, int) and status >= 500
    else:
        down = isinstance(exc, BotoCoreError | OSError)
    return (PhotoStoreDown if down else PhotoMissing)(type(exc).__name__)


@dataclass(frozen=True)
class Normalised:
    data: bytes
    width: int
    height: int


def is_photo_slot(doc_type: str, subtype: str = "") -> bool:
    """A document that must be normalised: the photo, or the applicant's signature picture."""
    return doc_type == "PHOTO" or (doc_type == "OTHER" and subtype == "SIGNATURE")


_strict_lock = threading.Lock()


@contextmanager
def _strict() -> Iterator[None]:
    """WeasyPrint switches ``ImageFile.LOAD_TRUNCATED_IMAGES`` on for the whole process when it is
    imported, so a picture cut off by an earlier read decoded "fine" and printed as a grey box.
    While we decode to check a picture the switch is off, so a cut-off picture raises."""
    from PIL import ImageFile

    with _strict_lock:
        previous = ImageFile.LOAD_TRUNCATED_IMAGES
        ImageFile.LOAD_TRUNCATED_IMAGES = False
        try:
            yield
        finally:
            ImageFile.LOAD_TRUNCATED_IMAGES = previous


def _open(data: bytes) -> Any:
    from PIL import Image

    with _strict():
        image = Image.open(io.BytesIO(data))
        if image.width * image.height > MAX_PIXELS:
            raise PhotoUnreadable("picture too large")
        image.load()  # a cut-off picture raises here instead of printing grey
    return image


def _to_rgb(image: Any) -> Any:
    """RGB, with transparency laid on white (a signature scan is often a PNG with alpha)."""
    from PIL import Image

    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        base = Image.new("RGB", rgba.size, (255, 255, 255))
        base.paste(rgba, mask=rgba.getchannel("A"))
        return base
    return image.convert("RGB")


def _decode_upright(data: bytes) -> Any:
    """The picture as RGB with its EXIF rotation applied."""
    from PIL import ImageOps

    try:
        image = _open(data)
        upright = ImageOps.exif_transpose(image)
        return _to_rgb(upright)
    except PhotoUnreadable:
        raise
    except Exception as exc:  # not an image, cut off, damaged
        raise PhotoUnreadable(type(exc).__name__) from exc


def _jpeg(image: Any) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=JPEG_QUALITY, optimize=True)  # no EXIF is written
    return buffer.getvalue()


def normalise(data: bytes) -> Normalised:
    """JPEG bytes of the picture: upright, RGB, no EXIF, within ``MAX_SIDE``."""
    from PIL import Image

    image = _decode_upright(data)
    image.thumbnail(MAX_SIDE, Image.Resampling.LANCZOS)
    return Normalised(_jpeg(image), image.width, image.height)


def needs_normalising(file: File, data: bytes) -> bool:
    """False for a file that already is what ``normalise`` would make (so a second pass changes
    nothing: the wizard validates the same file again on every save)."""
    if file.mime_type != "image/jpeg":
        return True
    try:
        image = _open(data)
    except Exception:
        return True
    orientation = image.getexif().get(0x0112, 1)
    return (
        image.mode != "RGB"
        or orientation != 1
        or image.width > MAX_SIDE[0]
        or image.height > MAX_SIDE[1]
        or "exif" in image.info
        or "icc_profile" in image.info
    )


def keep_originals() -> bool:
    return bool(settings_store.get_value("KEEP_ORIGINAL_UPLOADS", default=False))


def normalise_stored(*, actor: Any, file: File, request: Any = None) -> bool:
    """Replace the content of a stored PHOTO or SIGNATURE file by its normalised JPEG (same
    ``core_file`` row). Returns True when it changed; an object that cannot be read from storage
    is not judged (False), as in the quality check. Raises ``PhotoUnreadable`` for bytes that do
    not decode (the caller answers with its own "not an image" error); a PDF is not touched.

    The row is locked while it is rewritten, and the original object is deleted only after the
    caller's transaction commits: a submission that rolls back keeps its original picture."""
    if file.mime_type not in IMAGE_MIMES:
        return False
    with transaction.atomic():
        locked = File.objects.select_for_update().get(pk=file.pk)
        if locked.mime_type not in IMAGE_MIMES:
            return False
        try:
            data = storage.read_object(locked.object_key, max_bytes=MAX_READ_BYTES)
        except Exception as exc:  # storage down or the object is missing: not judged here
            logger.info("photo %s not read: %s", file.pk, type(exc).__name__)
            return False
        if len(data) > MAX_READ_BYTES:
            raise PhotoUnreadable("stored picture too large")
        if not needs_normalising(locked, data):
            _refresh(file, locked)
            return False
        result = normalise(data)
        key = storage.build_object_key(locked.object_key.split("/", 1)[0] or "core", "jpg")
        storage.put_object(key, result.data, "image/jpeg")
        old_key = locked.object_key
        before = {"object_key": old_key, "mime_type": locked.mime_type, "size": locked.size_bytes}
        locked.object_key = key
        locked.mime_type = "image/jpeg"
        locked.size_bytes = len(result.data)
        locked.sha256 = hashlib.sha256(result.data).hexdigest()
        try:
            locked.stamp(actor)
            locked.save(
                update_fields=[
                    "object_key",
                    "mime_type",
                    "size_bytes",
                    "sha256",
                    "updated_at",
                    "updated_by",
                ]
            )
        except Exception:
            _drop(key)
            raise
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="core.file",
            entity_id=locked.pk,
            before=before,
            after={
                "object_key": key,
                "mime_type": "image/jpeg",
                "size": locked.size_bytes,
                "normalised": True,
                "original_kept": keep_originals(),
            },
            request=request,
        )
        if not keep_originals():
            transaction.on_commit(lambda: _drop(old_key))
    _refresh(file, locked)
    return True


def _refresh(file: File, locked: File) -> None:
    for name in ("object_key", "mime_type", "size_bytes", "sha256", "updated_at", "updated_by_id"):
        setattr(file, name, getattr(locked, name))


def _drop(key: str) -> None:
    try:
        storage.delete_object(key)
    except Exception:  # an orphan object is harmless; the file row is already right
        logger.exception("could not remove object %s", key)


def is_decodable(file: File) -> bool | None:
    """True or False when the stored picture can or cannot be decoded (cached by content), None
    when it cannot be fetched (not judged). Read-only: a GET never rewrites a file."""
    try:
        return _decodes(file)
    except PhotoMissing:
        return None


def printable(file: File) -> bool:
    """Whether a document can print this picture. A store that does not answer is no reason to ask
    for a new photo, so it counts as printable; a missing or damaged picture does not."""
    try:
        return _decodes(file)
    except PhotoStoreDown:
        return True
    except PhotoMissing:
        return False


def _decodes(file: File) -> bool:
    if file.mime_type not in IMAGE_MIMES:
        return False
    cache_key = f"photo-decodes:{file.sha256}:{file.size_bytes}:{file.object_key}"
    known = cache.get(cache_key)
    if known is not None:
        return bool(known)
    try:
        data = storage.read_object(file.object_key, max_bytes=MAX_READ_BYTES)
    except Exception as exc:
        raise _fetch_error(exc) from exc
    ok = len(data) <= MAX_READ_BYTES
    if ok:
        try:
            _decode_upright(data)
        except PhotoUnreadable:
            ok = False
    cache.set(cache_key, ok, 3600)
    return ok


def read_image(file: File, *, max_bytes: int | None = None) -> bytes:
    """The stored bytes of a picture. A read that reaches the limit is an error (it used to cut the
    picture silently); bytes that do not decode as an image are an error as well."""
    limit = max_bytes or MAX_READ_BYTES
    try:
        data = storage.read_object(file.object_key, max_bytes=limit)
    except Exception as exc:
        raise _fetch_error(exc) from exc
    if len(data) > limit:
        raise PhotoUnreadable("picture larger than the read limit")
    _decode_upright(data)  # raises when it does not decode
    return data


def crop_to_box(data: bytes, *, box_w: float, box_h: float, long_side: int = 800) -> bytes:
    """JPEG of the centre of the picture, in the proportion of the box it is printed in."""
    from PIL import Image

    image = _decode_upright(data)
    target = box_w / box_h
    width, height = image.size
    if width / height > target:  # too wide: cut the sides
        new_w = round(height * target)
        left = (width - new_w) // 2
        image = image.crop((left, 0, left + new_w, height))
    else:  # too tall: cut the top and bottom evenly
        new_h = round(width / target)
        top = (height - new_h) // 2
        image = image.crop((0, top, width, top + new_h))
    if max(image.size) > long_side:
        factor = long_side / max(image.size)
        image = image.resize(
            (max(1, round(image.width * factor)), max(1, round(image.height * factor))),
            Image.Resampling.LANCZOS,
        )
    return _jpeg(image)


def embed_jpeg_uri(file: File, *, box_w: float, box_h: float, missing_ok: bool = False) -> str:
    """``data:`` URI of the picture cropped to the box (mm) it is printed in, or
    ``CARD_PHOTO_UNREADABLE`` when it cannot be read. ``missing_ok``: an object that cannot be
    fetched at all gives ``""`` (a document that prints its own "photo" placeholder box then);
    a cut-off or undecodable picture is always an error. A store that does not answer is
    ``PHOTO_STORE_UNAVAILABLE`` (503): the photo may be fine, so nobody is asked for another."""
    import base64

    try:
        data = crop_to_box(read_image(file), box_w=box_w, box_h=box_h)
    except PhotoMissing as exc:
        if missing_ok:
            return ""
        if isinstance(exc, PhotoStoreDown):
            raise BusinessRuleError.from_code(STORE_DOWN, status=503) from None
        raise BusinessRuleError.from_code("CARD_PHOTO_UNREADABLE") from None
    except PhotoUnreadable as exc:
        raise BusinessRuleError.from_code("CARD_PHOTO_UNREADABLE") from exc
    return "data:image/jpeg;base64," + base64.b64encode(data).decode()


def prepare(*, actor: Any, file: File, request: Any = None) -> bool:
    """``normalise_stored`` for a service that attaches a PHOTO or SIGNATURE: a file that is not an
    image answers ``DOCUMENT_NOT_IMAGE`` (the same message as the picture rules of Form-1)."""
    if file.mime_type not in IMAGE_MIMES:  # a PDF is not a photo
        raise BusinessRuleError.from_code("DOCUMENT_NOT_IMAGE")
    try:
        return normalise_stored(actor=actor, file=file, request=request)
    except PhotoUnreadable as exc:
        raise BusinessRuleError.from_code("DOCUMENT_NOT_IMAGE") from exc
