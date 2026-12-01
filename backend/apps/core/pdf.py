"""PDF rendering (WeasyPrint) with the project's Bangla font embedded.

``render`` turns a Django template (``backend/templates/pdf/``) into a PDF, stores it as a
``core_file`` and returns the row. The fonts are the Noto Sans Bengali files in
``backend/static/fonts/`` (SIL OFL 1.1, licence text next to them), so the output never depends on
whatever fonts the server happens to have. Shared by the driver card (P2.4) and, later, plates,
the Blue Book and certificates (P3.3/P3.4).
"""

from typing import Any

from django.conf import settings
from django.template.loader import render_to_string
from weasyprint import HTML  # type: ignore[import-untyped]

from . import files
from .enums import FilePurpose
from .models import File

FONT_DIR = settings.BASE_DIR / "static" / "fonts"
BN_REGULAR = "NotoSansBengali-Regular.ttf"
BN_BOLD = "NotoSansBengali-Bold.ttf"


def render_bytes(template: str, context: dict[str, Any]) -> bytes:
    """PDF bytes of ``template`` with ``context``. ``font_dir`` is added for @font-face, and
    ``city`` (name, contact lines, logo; X2.5) unless the caller passes its own."""
    from . import city

    # ``city`` is the corporation's name, contact lines and logo (X2.5): no template names it
    html = render_to_string(
        template, {"city": city.pdf_context(), **context, "font_dir": FONT_DIR.as_uri()}
    )
    pdf: bytes = HTML(string=html, base_url=str(settings.BASE_DIR)).write_pdf()
    return pdf


def render(
    template: str,
    context: dict[str, Any],
    *,
    actor: Any,
    name: str,
    purpose: str = FilePurpose.GENERATED_PDF,
    app: str = "core",
    request: Any = None,
) -> File:
    """Render, store in the object store and return the ``core_file`` row."""
    return files.store_generated(
        actor=actor,
        data=render_bytes(template, context),
        name=name,
        purpose=purpose,
        app=app,
        request=request,
    )
