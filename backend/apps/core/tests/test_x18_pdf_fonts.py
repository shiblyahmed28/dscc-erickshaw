"""X18 W27: every PDF template uses the bundled Bangla font (directly or through the shared
stylesheet), every font file it names exists, the Bangla font covers the digits, the taka sign and
the danda, and mixed Latin and Bangla text embeds only Noto fonts (the Latin letters come from the
server's Noto Sans, which the image installs) and reads back whole."""

import io
import re
from pathlib import Path
from typing import Any

from django.conf import settings
from fontTools.ttLib import TTFont  # type: ignore[import-untyped]
from pypdf import PdfReader
from weasyprint import HTML  # type: ignore[import-untyped]

from apps.core import pdf

TEMPLATES = Path(settings.BASE_DIR) / "templates" / "pdf"
FONTS = Path(settings.BASE_DIR) / "static" / "fonts"
BASE_CSS = TEMPLATES / "_pdf_base.css"


def bn(text: str) -> str:  # Latin digits as Bangla digits (U+09E6 to U+09EF)
    return "".join(chr(0x09E6 + int(c)) if c.isdigit() else c for c in text)


def _fonts_of(page: Any) -> list[Any]:
    return list(page["/Resources"]["/Font"].values())


def _font(ref: Any) -> Any:
    return ref.get_object()


def _faces(text: str) -> list[str]:
    return re.findall(r'url\("\{\{ font_dir \}\}/([^"]+)"\)', text)


def test_every_pdf_template_gets_a_bundled_bangla_font_that_exists():
    templates = sorted(TEMPLATES.glob("*.html"))
    assert len(templates) >= 20
    for template in templates:
        text = template.read_text(encoding="utf-8")
        own = _faces(text)
        shared = "_pdf_base" in text
        assert own or shared, f"{template.name}: no Bangla font declared"
        for file in own + (_faces(BASE_CSS.read_text(encoding="utf-8")) if shared else []):
            assert (FONTS / file).is_file(), f"{template.name}: {file} is missing"
        assert "system-ui" not in text, f"{template.name}: falls back to a system font"


def test_the_bangla_fonts_cover_the_digits_the_taka_sign_and_the_danda():
    wanted = {*range(0x09E6, 0x09F0), 0x09F3, 0x0964}
    for name in ("NotoSansBengali-Regular.ttf", "NotoSansBengali-Bold.ttf"):
        assert wanted <= set(TTFont(FONTS / name).getBestCmap()), name


def test_the_text_of_a_document_with_both_scripts_reads_back_with_only_noto_fonts():
    css = BASE_CSS.read_text(encoding="utf-8").replace("{{ font_dir }}", pdf.FONT_DIR.as_uri())
    html = (
        f"<style>{css}</style><body><h1>ঢাকা দক্ষিণ সিটি কর্পোরেশন</h1>"
        f"<p>Registration DSCC-ER-2026-000001 · রেজিস্ট্রেশন {bn('12345')} · ৳ {bn('1,200.00')}</p>"
        "<b>Bold Latin বোল্ড</b></body>"
    )
    data = HTML(string=html).write_pdf()
    reader = PdfReader(io.BytesIO(data))
    fonts = {
        str(_font(f)["/BaseFont"]).split("+")[-1] for page in reader.pages for f in _fonts_of(page)
    }
    assert fonts and all(name.startswith("Noto-Sans") for name in fonts), fonts
    text = "".join(page.extract_text() for page in reader.pages)
    for part in ("DSCC-ER-2026-000001", bn("12345"), "৳", "ঢাকা"):
        assert part in text, part
