"""X1.4: the Gazette Form-3 plate uses only the fonts bundled with the system, and they have every
letter it prints (the Bangla font has no Latin capitals, so ``E-RICKSHAW`` needs its own)."""

import io
import re
from pathlib import Path

from django.conf import settings
from fontTools.ttLib import TTFont  # type: ignore[import-untyped]
from pypdf import PdfReader

from apps.core import pdf

TEMPLATE = Path(settings.BASE_DIR) / "templates" / "pdf" / "plate_form3.html"
CONTEXT = {
    "width_mm": 210,
    "height_mm": 148,
    "design_width_mm": 210,
    "design_height_mm": 148,
    "design_scale": 1,
    "zone_colour": "#0a5",
    "registration_no_bn": "ঢাকা দক্ষিণ-গ-১২৩৪৫৬",
    "office_bn": "ঢাকা দক্ষিণ সিটি কর্পোরেশন",
    "qr": "",
    "qr_mm": 30,
}


def fonts_of(data: bytes) -> set[str]:
    names = set()
    for page in PdfReader(io.BytesIO(data)).pages:
        for font in page["/Resources"]["/Font"].values():
            names.add(str(font.get_object()["/BaseFont"]).split("+")[-1])
    return names


def cmap(name: str) -> set[int]:
    return set(TTFont(Path(settings.BASE_DIR) / "static" / "fonts" / name).getBestCmap())


def test_every_family_the_template_names_is_declared_from_a_bundled_file():
    html = TEMPLATE.read_text(encoding="utf-8")
    faces = dict(
        re.findall(
            r'@font-face \{ font-family: "([^"]+)";.*?url\("\{\{ font_dir \}\}/([^"]+)"\)', html
        )
    )
    used = set()
    for rule in re.findall(
        r"font-family: ([^;}]+)[;}]", re.sub(r"@font-face \{[^}]*\}[^\n]*", "", html)
    ):
        used |= set(re.findall(r'"([^"]+)"', rule))
        assert "sans-serif" not in rule, rule  # no fallback to a server font
    assert used and used <= set(faces)
    for file in faces.values():
        assert (Path(settings.BASE_DIR) / "static" / "fonts" / file).is_file()


def test_the_bundled_fonts_cover_the_english_word_and_the_bangla_text():
    assert {ord(c) for c in "E-RICKSHAW"} <= cmap("NotoSans-Bold-Latin.ttf")
    bangla = CONTEXT["registration_no_bn"] + CONTEXT["office_bn"]
    assert {ord(c) for c in bangla if c != " "} <= cmap("NotoSansBengali-Bold.ttf")


def test_the_rendered_plate_embeds_only_the_bundled_fonts():
    found = fonts_of(pdf.render_bytes("pdf/plate_form3.html", CONTEXT))
    # nothing else: a server font (the old "Noto Sans" fallback) would show here under its name
    assert found <= {"Noto-Sans-Bengali", "Noto-Sans-Bengali-Bold", "Plate-Latin-Bold"}, found
    assert "Plate-Latin-Bold" in found and any("Bengali" in name for name in found), found
