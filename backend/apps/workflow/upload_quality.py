"""Quality checks of the pictures uploaded with Form-1 (W5.3).

The type and the size of a file are checked when it is uploaded (``core.files``). Here: an NID copy,
a photo or a signature must be an image with a minimum resolution (settings ``DOC_MIN_*``,
``SIGNATURE_MIN_*``), and an NID copy or photo gets a sharpness score; below ``DOC_BLUR_MIN_SCORE``
the picture is flagged as blurred (a warning, never a refusal). The score is the variance of the
edge-filtered grey picture, computed on a reduced copy so it does not depend on the camera size.
A file that cannot be read (storage down, not an image) is not judged here.
"""

import io
import logging
from dataclasses import dataclass
from typing import Any

from django.core.cache import cache

from apps.core import settings_store, storage
from apps.core.models import File

logger = logging.getLogger(__name__)

IMAGE_MIMES = ("image/jpeg", "image/png", "image/webp")  # what a phone camera produces
SHARPNESS_KEYS = ("nid_copy", "photo")  # a signature is mostly white: no sharpness score
QUALITY_KEYS = ("nid_copy", "photo", "signature")
_SCALE_TO = 800  # the long side the sharpness is measured at
_CACHE_SECONDS = 3600
_MAX_BYTES = 15 * 1024 * 1024
_MAX_PIXELS = 40_000_000  # a picture larger than this is not decoded (memory)


@dataclass(frozen=True)
class Quality:
    width: int
    height: int
    sharpness: float

    def as_dict(self) -> dict[str, Any]:
        return {"width": self.width, "height": self.height, "sharpness": round(self.sharpness, 1)}


def measure(data: bytes) -> Quality:
    """Width, height and sharpness of an image."""
    from PIL import Image, ImageFilter, ImageStat

    with Image.open(io.BytesIO(data)) as image:
        width, height = image.size
        if width * height > _MAX_PIXELS:
            raise ValueError("picture too large to measure")
        grey = image.convert("L")
    long_side = max(width, height)
    if long_side > _SCALE_TO:
        factor = _SCALE_TO / long_side
        grey = grey.resize((max(1, round(width * factor)), max(1, round(height * factor))))
    edges = grey.filter(ImageFilter.FIND_EDGES)
    # the filter copies the outer pixel rows unchanged: leave them out of the measurement
    w, h = edges.size
    inner = edges.crop((2, 2, w - 2, h - 2)) if w > 8 and h > 8 else edges
    return Quality(width, height, float(ImageStat.Stat(inner).var[0]))


def quality_of(file: File) -> Quality | None:
    """The quality of a stored picture (cached by content), or None when it is not a readable
    image. Never raises: a storage, cache or decoding failure means "not judged"."""
    if file.mime_type not in IMAGE_MIMES:
        return None
    key = f"upload-quality:{file.sha256}:{file.object_key}"
    try:
        cached = cache.get(key)
        if cached is not None:
            return Quality(**cached)
        data = storage.read_object(file.object_key, max_bytes=_MAX_BYTES)
        if len(data) > _MAX_BYTES:  # read_object stops at the limit: a cut picture is not judged
            return None
        quality = measure(data)
        cache.set(key, quality.as_dict(), _CACHE_SECONDS)
    except Exception as exc:  # storage, cache or a damaged picture: judged by an officer instead
        logger.info("quality of file %s not measured: %s", file.pk, type(exc).__name__)
        return None
    return quality


def minimum_size(key: str) -> tuple[int, int]:
    if key == "signature":
        return (
            int(settings_store.get_value("SIGNATURE_MIN_WIDTH_PX", default=200)),
            int(settings_store.get_value("SIGNATURE_MIN_HEIGHT_PX", default=60)),
        )
    return (
        int(settings_store.get_value("DOC_MIN_WIDTH_PX", default=600)),
        int(settings_store.get_value("DOC_MIN_HEIGHT_PX", default=400)),
    )


def too_small(key: str, quality: Quality) -> bool:
    min_w, min_h = minimum_size(key)
    # a photo held the other way round is still fine
    big, small = max(quality.width, quality.height), min(quality.width, quality.height)
    return big < max(min_w, min_h) or small < min(min_w, min_h)


def blurred(key: str, quality: Quality) -> bool:
    limit = int(settings_store.get_value("DOC_BLUR_MIN_SCORE", default=20))
    return key in SHARPNESS_KEYS and limit > 0 and quality.sharpness < limit


@dataclass(frozen=True)
class Findings:
    """What is wrong with one uploaded picture (an NID copy may also be a PDF)."""

    not_image: bool = False
    too_small: bool = False
    blurred: bool = False
    quality: Quality | None = None


def assess(key: str, file: File) -> Findings:
    """Type, resolution and sharpness of a document picture by its key (``nid_copy``, ``photo``,
    ``signature``); shared by the Form-1 documents step and a document added after a return."""
    if file.mime_type not in IMAGE_MIMES:
        return Findings(not_image=key != "nid_copy")  # a PDF scan of the NID is fine
    quality = quality_of(file)
    if quality is None:
        return Findings()
    if too_small(key, quality):
        return Findings(too_small=True, quality=quality)
    return Findings(blurred=blurred(key, quality), quality=quality)


def key_of(doc_type: str, subtype: str = "") -> str:
    """The wizard's document key of a stored document (empty when it has no quality check)."""
    if doc_type == "NID_COPY":
        return "nid_copy"
    if doc_type == "PHOTO":
        return "photo"
    if doc_type == "OTHER" and subtype == "SIGNATURE":
        return "signature"
    return ""
