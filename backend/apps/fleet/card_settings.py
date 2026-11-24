# ruff: noqa: RUF001
"""Registration card settings (R5.3, Settings → Documents → Card).

Stored in ``core_setting`` (group ``card``): background colour, size (A6 or CR80), which dates are
printed, crop marks, and the Bangla rules text printed on the back (``CARD_RULES_BN``, a small
allowed set of HTML tags; anything else is stripped). The default rules are a **draft** written
from S.R.O. 384-Law/2026 (as amended by S.R.O. 392-Law/2026), each rule citing its Gazette rule
number; DSCC must confirm them (ABOUT.md, TODO.md).
"""

import re
from dataclasses import asdict, dataclass, field
from html import escape
from html.parser import HTMLParser
from typing import Any

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import Setting

GROUP = "card"
KEY = "CARD_LAYOUT"
RULES_KEY = "CARD_RULES_BN"
SIZES = {"A6": (105.0, 148.0), "CR80": (54.0, 85.6)}  # portrait, mm
DATE_KEYS = ("registration", "renewal", "fitness")
DATE_LABELS_BN = {"registration": "নিবন্ধন", "renewal": "নবায়ন", "fitness": "ফিটনেস"}
RULES_MAX_CHARS = 6000
ALLOWED_TAGS = {"p", "ol", "ul", "li", "b", "strong", "i", "em", "br"}
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")

DEFAULT_RULES_BN = (
    "<ol>"
    "<li>নিবন্ধন বা নিবন্ধন নবায়ন ছাড়া কোনো ই-রিকশা সড়কে চালানো যাবে না। (বিধি ৪(১০))</li>"
    "<li>নিবন্ধনের অর্থনৈতিক মেয়াদ নিবন্ধনের তারিখ থেকে ১২ (বারো) বছর; মেয়াদ শেষে নিবন্ধন ও "
    "নম্বর প্লেট বাতিল হবে। প্রতি বছর নিবন্ধন নবায়ন করতে হবে। (বিধি ৫(২), তফসিল-২)</li>"
    "<li>নিবন্ধন ও নবায়নের জন্য বুয়েট নির্ধারিত মানের, সংশ্লিষ্ট ট্রাফিক বিভাগ কর্তৃক প্রতিস্বাক্ষরিত "
    "ফিটনেস সনদ থাকতে হবে। (বিধি ৪(১১))</li>"
    "<li>কিউআর কোডযুক্ত নিবন্ধন নম্বর ও নম্বর প্লেট ই-রিকশার দৃশ্যমান স্থানে প্রদর্শন করতে হবে। "
    "(বিধি ৪(৪))</li>"
    "<li>যান্ত্রিক বা নিরাপত্তাজনিত ত্রুটিযুক্ত অথবা নিবন্ধনহীন ই-রিকশা সড়কে চালানো যাবে না। "
    "(বিধি ৬(১))</li>"
    "<li>নকশা অনুযায়ী চালক ছাড়া ২ (দুই) বা ৪ (চার) জনের বেশি যাত্রী বহন করা যাবে না এবং যাত্রীর "
    "নিজস্ব মালামাল ছাড়া বাণিজ্যিক পণ্য পরিবহন করা যাবে না। (বিধি ৮(১), ৮(২))</li>"
    "<li>নিবন্ধিত জোনের বাইরে চালানো যাবে না; এক সিটি কর্পোরেশনে নিবন্ধিত ই-রিকশা অন্য সিটি "
    "কর্পোরেশনের এলাকায় বাণিজ্যিকভাবে চালানো যাবে না। (বিধি ৪(৯), ৯(২))</li>"
    "<li>জাতীয় মহাসড়ক, এক্সপ্রেসওয়ে, বিআরটি করিডোর ও নিষিদ্ধ ঘোষিত সড়কে এবং ফুটপাতে ই-রিকশা "
    "চালানো যাবে না। (বিধি ৭(১), ৭(২))</li>"
    "<li>চালক সর্বদা সড়কের বাম লেনে চালাবেন, গাড়ি চালানোর সময় মোবাইল ফোন ব্যবহার করবেন না; "
    "স্কুল, হাসপাতাল, উপাসনালয় বা জনবহুল স্থানের কাছে গতি ঘণ্টায় ১৫ কিলোমিটারের বেশি হবে না। "
    "(বিধি ৭(৩), ৭(৪), ৮(৪))</li>"
    "<li>অননুমোদিত ব্যাটারি ব্যবহার এবং মোটর বা কাঠামো পরিবর্তন অপরাধ। ব্যবহার অযোগ্য ব্যাটারি "
    "শুধু অনুমোদিত প্রতিনিধি বা সংগ্রাহকের কাছে হস্তান্তর করতে হবে। (বিধি ১৫(২), ১৯)</li>"
    "<li>দুর্ঘটনা ঘটলে চালক অবিলম্বে গাড়ি থামাবেন, আহতদের সহায়তা করবেন এবং সংশ্লিষ্ট পুলিশ "
    "কর্তৃপক্ষকে জানাবেন। (বিধি ১৮)</li>"
    "</ol>"
)


@dataclass(frozen=True)
class CardLayout:
    background: str = "#F4EE9A"
    size: str = "A6"  # A6 | CR80
    show_dates: list[str] = field(default_factory=lambda: ["registration", "renewal", "fitness"])
    crop_marks: bool = False

    @property
    def size_mm(self) -> tuple[float, float]:
        return SIZES[self.size]

    @property
    def compact(self) -> bool:
        return self.size == "CR80"


class _Sanitiser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.open: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ALLOWED_TAGS:  # attributes are always dropped
            if tag == "br":
                self.out.append("<br>")
            else:
                self.out.append(f"<{tag}>")
                self.open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in self.open:
            while self.open:
                top = self.open.pop()
                self.out.append(f"</{top}>")
                if top == tag:
                    break

    def handle_data(self, data: str) -> None:
        self.out.append(escape(data, quote=False))

    def close_all(self) -> str:
        while self.open:
            self.out.append(f"</{self.open.pop()}>")
        return "".join(self.out)


_DROP_CONTENT = re.compile(r"<(script|style)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)


def sanitise_rules(html: str) -> str:
    """Only ``p ol ul li b strong i em br`` survive, without attributes; ``script``/``style``
    blocks are dropped with their content; text is escaped."""
    parser = _Sanitiser()
    parser.feed(_DROP_CONTENT.sub("", html))
    parser.close()
    return parser.close_all().strip()


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def get_layout() -> CardLayout:
    row = Setting.objects.filter(code=KEY).first()
    stored = row.value if row is not None else {}
    known = {k: v for k, v in stored.items() if k in CardLayout.__dataclass_fields__}
    return CardLayout(**known)


def get_rules() -> str:
    row = Setting.objects.filter(code=RULES_KEY).first()
    if row is not None and isinstance(row.value.get("v"), str) and row.value["v"].strip():
        return str(row.value["v"])
    return DEFAULT_RULES_BN


def is_default_rules() -> bool:
    row = Setting.objects.filter(code=RULES_KEY).first()
    return row is None or not str(row.value.get("v", "")).strip()


def validate(data: dict[str, Any]) -> CardLayout:
    layout = CardLayout(**{k: v for k, v in data.items() if k in CardLayout.__dataclass_fields__})
    if not _HEX.match(layout.background):
        raise _err("CARD_SETTING_INVALID", field="background")
    if layout.size not in SIZES:
        raise _err("CARD_SETTING_INVALID", field="size")
    if any(d not in DATE_KEYS for d in layout.show_dates):
        raise _err("CARD_SETTING_INVALID", field="show_dates")
    return CardLayout(
        background=layout.background.upper(),
        size=layout.size,
        show_dates=[d for d in DATE_KEYS if d in layout.show_dates],
        crop_marks=bool(layout.crop_marks),
    )


def save(
    *, actor: Any, data: dict[str, Any], rules: str | None = None, request: Any = None
) -> CardLayout:
    before = get_layout()
    layout = validate({**asdict(before), **data})
    Setting.objects.update_or_create(code=KEY, defaults={"group": GROUP, "value": asdict(layout)})
    after: dict[str, Any] = asdict(layout)
    if rules is not None:
        if len(rules) > RULES_MAX_CHARS:
            raise _err("CARD_SETTING_INVALID", field="rules")
        clean = sanitise_rules(rules)
        Setting.objects.update_or_create(
            code=RULES_KEY, defaults={"group": GROUP, "value": {"v": clean}}
        )
        after["rules_changed"] = True
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="core.setting",
        entity_id=KEY,
        before=asdict(before),
        after=after,
        request=request,
    )
    return layout
