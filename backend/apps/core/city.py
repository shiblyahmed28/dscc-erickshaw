"""The city corporation that runs the system (X2.5, ADR-X28).

Everything that names the city (a PDF heading, an e-mail, an SMS, a number prefix, the portal's
title and logo, the map's centre) reads it here, from the ``city`` group of the DSCC settings
(``settings_registry``), so another city corporation can run the same software by changing
settings. The defaults are today's values. Nothing in this module is secret: ``public()`` is what
the unauthenticated ``GET /api/v1/core/city/`` returns.

Only text that is shown or printed comes from here. ``OrganisationKind.DSCC``, role and permission
names, the payee code ``DSCC`` and the ``DSCC_BIN`` setting are the system's own identifiers for
the operating corporation and stay as they are (multi-tenancy is out of scope)."""

import base64
import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.conf import settings as django_settings
from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from . import settings_store
from .models import File, Setting

logger = logging.getLogger(__name__)
IMAGE_DIR = django_settings.BASE_DIR / "static" / "images"
BUNDLED_LOGO = IMAGE_DIR / "dscc-logo.png"
LOGO_MIME = ("image/png", "image/jpeg", "image/webp")
LOGO_MAX_BYTES = 2 * 1024 * 1024  # a logo is small; this also bounds what a PDF embeds


@dataclass(frozen=True)
class City:
    code: str
    name_bn: str
    name_en: str
    short_bn: str
    plate_bn: str
    plate_en: str
    address_bn: str
    address_en: str
    website: str
    hotline: str
    logo_file_id: str
    map_lat: Decimal
    map_lng: Decimal
    map_zoom: int

    @property
    def short_en(self) -> str:
        """The code doubles as the English short name ("DSCC")."""
        return self.code


def _text(key: str) -> str:
    return str(settings_store.get_value(key, default="") or "").strip()


_VERSION_KEY = "city:version"
_TTL = 600  # a safety net; a saved setting bumps the version at once


def _version() -> int:
    version = cache.get(_VERSION_KEY)
    if version is None:
        version = time.time_ns()
        cache.set(_VERSION_KEY, version, None)
    return int(version)


@receiver([post_save, post_delete], sender=Setting)
def _setting_changed(sender: Any, **kwargs: Any) -> None:
    cache.set(_VERSION_KEY, time.time_ns(), None)


def get_city() -> City:
    """The city's settings. Every status word of a list calls this, so it is cached (X18 T8: a
    citizen's list cost 28 queries); any saved setting, and a new day, start it afresh."""
    key = f"city:{_version()}:{timezone.localdate().isoformat()}"
    city = cache.get(key)
    if city is None:
        city = _read_city()
        cache.set(key, city, _TTL)
    return city


def _read_city() -> City:
    return City(
        code=_text("CITY_CODE"),
        name_bn=_text("CITY_NAME_BN"),
        name_en=_text("CITY_NAME_EN"),
        short_bn=_text("CITY_SHORT_BN"),
        plate_bn=_text("PLATE_CITY_BN"),
        plate_en=_text("PLATE_CITY_EN"),
        address_bn=_text("CITY_ADDRESS_BN"),
        address_en=_text("CITY_ADDRESS_EN"),
        website=_text("CITY_WEBSITE"),
        hotline=_text("CITY_HOTLINE"),
        logo_file_id=_text("CITY_LOGO"),
        map_lat=Decimal(_text("MAP_CENTER_LAT") or "0"),
        map_lng=Decimal(_text("MAP_CENTER_LNG") or "0"),
        map_zoom=int(settings_store.get_value("MAP_DEFAULT_ZOOM", default=12)),
    )


def fill(text: str) -> str:
    """``{city_short_bn}``, ``{city_short_en}``, ``{city_name_bn}``, ``{city_name_en}`` in a fixed
    text become the city's words (a plain replace: other braces are left alone). For texts that
    live in code, such as the applicant's status wording."""
    if "{city_" not in text:
        return text
    c = get_city()
    for token, value in (
        ("{city_short_bn}", c.short_bn),
        ("{city_short_en}", c.short_en),
        ("{city_name_bn}", c.name_bn),
        ("{city_name_en}", c.name_en),
    ):
        text = text.replace(token, value)
    return text


def registration_prefix() -> str:
    """``DSCC-ER``: how a registration number starts (``numbering.registration_no``); a search
    term that starts with it is read as a registration number."""
    return f"{get_city().code}-ER"


def check_logo(file_id: str) -> None:
    """``CITY_LOGO`` must be empty (the bundled logo) or the id of an uploaded image of a size a
    document can carry; anything else is ``CITY_LOGO_INVALID``."""
    from .exceptions import BusinessRuleError

    if not file_id:
        return
    file = File.objects.filter(pk=file_id).first() if _is_uuid(file_id) else None
    # X2 audit: the logo is served without signing in, so only a file uploaded for no other purpose
    # (not a person's document or photo) may be named
    if (
        file is None
        or file.purpose != "OTHER"
        or file.mime_type not in LOGO_MIME
        or file.size_bytes > LOGO_MAX_BYTES
    ):
        raise BusinessRuleError.from_code("CITY_LOGO_INVALID")


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
    except ValueError:
        return False
    return True


def logo_file() -> File | None:
    """The uploaded logo, or ``None`` when none is set (or its row is gone)."""
    file_id = get_city().logo_file_id
    return File.objects.filter(pk=file_id).first() if file_id else None


def logo_bytes() -> tuple[bytes, str]:
    """``(bytes, mime)`` of the logo: the uploaded one, else the bundled image. An uploaded file
    that cannot be read falls back to the bundled one, so a document is never left without it."""
    from . import storage

    file = logo_file()
    if file is not None:
        try:
            return storage.read_object(file.object_key, max_bytes=LOGO_MAX_BYTES), file.mime_type
        except Exception:  # a missing or unreadable object must not stop a PDF
            logger.warning("the city logo %s cannot be read; the bundled logo is used", file.pk)
    return BUNDLED_LOGO.read_bytes(), "image/png"


def logo_data_uri() -> str:
    data, mime = logo_bytes()
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def text_context() -> dict[str, Any]:
    """The ``city`` object for a template that shows no logo (an e-mail): ``{{ city.name_bn }}``,
    ``{{ city.short_bn }}``, ``{{ city.short_en }}``, ``{{ city.code }}``, ``{{ city.website }}``,
    and so on."""
    c = get_city()
    return {
        "code": c.code,
        "name_bn": c.name_bn,
        "name_en": c.name_en,
        "short_bn": c.short_bn,
        "short_en": c.short_en,
        "address_bn": c.address_bn,
        "address_en": c.address_en,
        "website": c.website,
        "hotline": c.hotline,
    }


def pdf_context() -> dict[str, Any]:
    """``text_context`` plus the logo as a data URI: the ``city`` object of every PDF template
    (``core.pdf.render_bytes`` adds it), e.g. ``{{ city.name_bn }}``, ``{{ city.logo }}``."""
    return {**text_context(), "logo": logo_data_uri()}


def message_values() -> dict[str, Any]:
    """The city as notification-template variables (``{{ city_name }}``, ``{{ city_short }}``): one
    bilingual value each, so the sentence follows the language of the message."""
    c = get_city()
    return {
        "city_name": {"bn": c.name_bn, "en": c.name_en},
        "city_short": {"bn": c.short_bn, "en": c.short_en},
    }


def public() -> dict[str, Any]:
    """What an anonymous visitor may see (``GET /api/v1/core/city/``): names, contact lines, the
    map and where the logo is. ``logo_url`` is ``None`` for the bundled logo (the apps ship it)."""
    c = get_city()
    return {
        "code": c.code,
        "name_bn": c.name_bn,
        "name_en": c.name_en,
        "short_bn": c.short_bn,
        "short_en": c.short_en,
        "address_bn": c.address_bn,
        "address_en": c.address_en,
        "website": c.website,
        "hotline": c.hotline,
        "logo_url": f"/api/v1/core/city/logo/?v={c.logo_file_id}" if c.logo_file_id else None,
        "map": {"lat": float(c.map_lat), "lng": float(c.map_lng), "zoom": c.map_zoom},
    }
