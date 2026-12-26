"""The registry of master settings (W1.2, ADR-W-008): which keys exist, what type they are, their
defaults, who owns them and which permission changes them. The settings pages are rendered from it,
so a later sub-phase adds a setting with one ``SettingDef`` line (and a permission when it opens a
new group).

Three owners (REVISION_W §7): DSCC (edited by DSCC admins), POLICE (police admins) and SYSTEM
(the super admin). The super admin holds every permission, so edits all of them. Regulated values
(fees, limits, deadlines) are not here: they stay in ``core_regulatory_rule`` and
``finance_fee_type``.

``managed=True`` marks the structured settings that already have their own editor page (number
format, plate, card, signatory, BIN, chassis fields): they are versioned and listed here with their
permission and link, but not rendered by the generic form.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from . import modules as m
from .exceptions import BusinessRuleError

BOOL, INT, DECIMAL, TEXT, JSON, CHOICE = "bool", "int", "decimal", "text", "json", "choice"
TYPES = (BOOL, INT, DECIMAL, TEXT, JSON, CHOICE)
OWNERS = ("DSCC", "POLICE", "SYSTEM")
# X3.5: the module each settings group belongs to (its settings tab and permission module); a new
# group is added here too, or the registry refuses to load
GROUP_MODULES: dict[tuple[str, str], str] = {
    ("DSCC", "registration"): m.REGISTRATION,
    ("DSCC", "citizen"): m.REGISTRATION,
    ("DSCC", "card"): m.REGISTRATION,
    ("DSCC", "plate"): m.REGISTRATION,
    ("DSCC", "number_format"): m.REGISTRATION,
    ("DSCC", "fleet"): m.MANUFACTURER,
    ("DSCC", "chassis"): m.MANUFACTURER,  # X9.1 H.4 (4): the chassis limits are the manufacturer's
    ("DSCC", "garage"): m.GARAGE,
    ("DSCC", "licence"): m.LICENSING,
    ("DSCC", "nid_limits"): m.LICENSING,
    ("DSCC", "driving"): m.DRIVING,  # X6.1: the driving licence module's own settings
    ("DSCC", "mushak"): m.FINANCE,
    ("DSCC", "refund"): m.FINANCE,  # X9.1 H.4 (4): the refund switches are the finance module's
    ("DSCC", "city"): m.ADMINISTRATION,
    ("DSCC", "appearance"): m.ADMINISTRATION,  # X12.1: the UI styles
    ("DSCC", "signatory"): m.ADMINISTRATION,
    ("DSCC", "tags"): m.ADMINISTRATION,  # X13.1: smart plates and chassis chips
    ("POLICE", "fitness"): m.POLICE_FITNESS,
    ("POLICE", "countersign"): m.POLICE_FITNESS,
    ("POLICE", "assignment"): m.POLICE_FITNESS,
    ("POLICE", "enforcement"): m.ENFORCEMENT,
    ("SYSTEM", "system"): m.ADMINISTRATION,
}


@dataclass(frozen=True)
class SettingDef:
    key: str
    owner: str
    group: str
    type: str
    default: Any
    label_bn: str
    label_en: str
    help_bn: str = ""
    help_en: str = ""
    permission: str = ""
    choices: tuple[str, ...] = ()
    minimum: int | None = None
    maximum: int | None = None
    managed: bool = False  # edited by its own page; the generic form skips it
    editor: str = ""  # path of that page
    item: str = ""  # element type of a json list: "int" or "text"
    pattern: str = ""  # a text must match it completely (when not empty)
    required: bool = False  # a text may not be empty
    extra: dict[str, Any] = field(default_factory=dict, compare=False)

    @property
    def module(self) -> str:
        return GROUP_MODULES[(self.owner, self.group)]

    def as_dict(self) -> dict[str, Any]:
        return {
            "module": self.module,
            "key": self.key,
            "owner": self.owner,
            "group": self.group,
            "type": self.type,
            "default": self.default,
            "label_bn": self.label_bn,
            "label_en": self.label_en,
            "help_bn": self.help_bn,
            "help_en": self.help_en,
            "permission": self.permission,
            "choices": list(self.choices),
            "minimum": self.minimum,
            "maximum": self.maximum,
            "managed": self.managed,
            "editor": self.editor,
            "item": self.item,
            "protection": bool(self.extra.get("protection")),  # X16: a chassis protection switch
            "depends_on": str(self.extra.get("depends_on", "")),  # greyed out while that is off
        }


def _perm(owner: str, group: str) -> str:
    return "settings.system" if owner == "SYSTEM" else f"settings.{owner.lower()}.{group}"


def _d(
    key: str,
    owner: str,
    group: str,
    type_: str,
    default: Any,
    label_bn: str,
    label_en: str,
    help_bn: str = "",
    help_en: str = "",
    **kw: Any,
) -> SettingDef:
    return SettingDef(
        key, owner, group, type_, default, label_bn, label_en, help_bn, help_en,
        kw.pop("permission", _perm(owner, group)), **kw,
    )  # fmt: skip


# ------------------------------------------------------------------ DSCC
_DSCC_REG = "registration"
_DSCC_CIT = "citizen"
_DSCC_LIC = "licence"
_DSCC_GAR = "garage"
_DSCC_CITY = "city"  # X2.5: the city corporation that runs the system
_DSCC_NID = "nid_limits"  # X2.6: per-NID limits of the licence kinds
_DSCC_DRV = "driving"  # X6.1: the driving licence module's own settings
_DSCC_CHASSIS = "chassis"  # X9.1 H.4 (4): the chassis limits (manufacturer's own module)
_DSCC_REFUND = "refund"  # X9.1 H.4 (4): the refund switches (the finance module's)
_DSCC_APPEARANCE = "appearance"  # X12.1: which UI style people see
# X12.1: the UI styles (frontend ``shared/style/styles.ts`` holds the same ids)
UI_STYLE_CLASSIC = "classic"
UI_STYLES: tuple[str, ...] = (UI_STYLE_CLASSIC, "nothi", "poth")
# X3.2: the document keys a licence application may carry (workflow.required_documents)
_LICENCE_DOC_KEYS = (
    "nid_copy",
    "photo",
    "medical_certificate",
    "training_certificate",
    "education_certificate",
    "trade_licence",
    "company_registration",
    "tin_certificate",
    "premises_deed",
    "fire_safety",
    "electricity",
    "model_specification",
    "buet_clearance",
    # X5.1: the manufacturer application
    "bin_certificate",
    "environment_clearance",
    "product_brochure",
    "quality_control_plan",
    "battery_takeback",
    "model_photo_front",
    "model_photo_back",
    "model_photo_left",
    "model_photo_right",
    # X7.1: the garage / charging point application
    "garage_photo_front",
    "garage_photo_inside",
    "garage_photo_chargers",
    "garage_photo_meter",
    "electricity_meter",
    "government_approval",
)

_DEFS: list[SettingDef] = [
    # ---- X2.5: the city identity (read through ``core.city.get_city``)
    _d(
        "UI_STYLE_DEFAULT",
        "DSCC",
        _DSCC_APPEARANCE,
        CHOICE,
        UI_STYLE_CLASSIC,
        "সবার জন্য ডিফল্ট চেহারা",
        "Default look for everyone",
        "যে নিজে বাছেননি তিনি এই চেহারা দেখেন: classic (পুরোনো), nothi (নগর নথি), poth (পথ)। চালু চেহারার তালিকায় থাকতে হবে।",  # noqa: E501
        "The look of anyone who has not chosen one: classic, nothi (City File) or poth (Path). It must be in the list of styles on offer.",  # noqa: E501
        choices=UI_STYLES,
    ),
    _d(
        "UI_STYLE_USER_SWITCH",
        "DSCC",
        _DSCC_APPEARANCE,
        BOOL,
        True,
        "ব্যবহারকারী নিজে চেহারা বদলাতে পারবেন",
        "Users may choose their own look",
        "বন্ধ থাকলে সবাই ডিফল্ট চেহারা দেখেন।",
        "When off, everybody sees the default look.",
    ),
    _d(
        "UI_STYLES_ENABLED",
        "DSCC",
        _DSCC_APPEARANCE,
        JSON,
        list(UI_STYLES),
        "ব্যবহারকারীদের জন্য চালু চেহারা",
        "Styles on offer to users",
        "প্রতি লাইনে একটি: classic, nothi, poth। ডিফল্ট চেহারা বাদ দেওয়া যায় না।",
        "One per line: classic, nothi, poth. The default look cannot be left out.",
        item="text",
        choices=UI_STYLES,
        required=True,
    ),
    _d(
        "CITY_CODE",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "DSCC",
        "শহরের কোড",
        "City code",
        "নতুন নিবন্ধন ও চালক নম্বরের শুরুতে বসে (যেমন DSCC-ER-২০২৬-…) এবং ইংরেজি সংক্ষিপ্ত নাম হিসেবে ব্যবহৃত হয়। বড় হাতের ইংরেজি অক্ষর ও অঙ্ক, ২ থেকে ১০ অক্ষর। আগের নম্বর বদলায় না।",  # noqa: E501
        "The prefix of new registration and driver numbers (for example DSCC-ER-2026-…) and the short English name. Capital letters and digits, 2 to 10 characters. Numbers already issued do not change.",  # noqa: E501
        pattern=r"[A-Z][A-Z0-9]{1,9}",
        required=True,
    ),
    _d(
        "CITY_NAME_BN",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "ঢাকা দক্ষিণ সিটি কর্পোরেশন",
        "শহরের নাম (বাংলা)",
        "City name (Bangla)",
        "সব নথি, ইমেইল ও পোর্টালের শিরোনামে।",
        "On every document, e-mail and portal heading.",
        required=True,
    ),
    _d(
        "CITY_NAME_EN",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "Dhaka South City Corporation",
        "শহরের নাম (ইংরেজি)",
        "City name (English)",
        "ইংরেজি নথি, ইমেইল ও পোর্টালের শিরোনামে।",
        "On English documents, e-mails and portal headings.",
        required=True,
    ),
    _d(
        "CITY_SHORT_BN",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "ডিএসসিসি",
        "সংক্ষিপ্ত নাম (বাংলা)",
        "Short name (Bangla)",
        "বার্তা ও বাক্যের ভেতরে (যেমন “ডিএসসিসির নাগরিক পোর্টাল”)।",
        "Inside messages and sentences.",
        required=True,
    ),
    _d(
        "PLATE_CITY_BN",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "ঢাকা দক্ষিণ",
        "নম্বর প্লেটের শহরের নাম (বাংলা)",
        "Plate city name (Bangla)",
        "নম্বর প্লেটের শুরুর অংশ। নম্বরের বিন্যাস সম্পাদক যে মান রাখে সেটাই প্রাধান্য পায়।",
        "The first part of the plate number. A value saved in the number format editor wins.",
        required=True,
    ),
    _d(
        "PLATE_CITY_EN",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "Dhaka South",
        "নম্বর প্লেটের শহরের নাম (ইংরেজি)",
        "Plate city name (English)",
        "ইংরেজিতে লেখা নিবন্ধন নম্বরের শুরুর অংশ।",
        "The first part of the registration number written in English.",
        required=True,
    ),
    _d(
        "CITY_ADDRESS_BN",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "নগর ভবন, ঢাকা-১০০০",
        "ঠিকানা (বাংলা)",
        "Address (Bangla)",
        "চালান ও চিঠির মাথায়। খালি হলে ঠিকানা ছাপা হয় না।",
        "On invoices and letters. Empty: no address is printed.",
    ),
    _d(
        "CITY_ADDRESS_EN",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "Nagar Bhaban, Dhaka-1000",
        "ঠিকানা (ইংরেজি)",
        "Address (English)",
        "ইংরেজি চালান ও চিঠির মাথায়। খালি হলে ঠিকানা ছাপা হয় না।",
        "On English invoices and letters. Empty: no address is printed.",
    ),
    _d(
        "CITY_WEBSITE",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "www.dscc.gov.bd",
        "ওয়েবসাইট",
        "Website",
        "নম্বর প্লেট ও নথির নিচে।",
        "On the plate and at the foot of documents.",
        pattern=r"[A-Za-z0-9][A-Za-z0-9.\-/:_]{2,100}",
    ),
    _d(
        "CITY_HOTLINE",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "",
        "হটলাইন",
        "Hotline",
        "খালি হলে ছাপা হয় না।",
        "Empty: not printed.",
    ),
    _d(
        "CITY_OFFICE_HOURS_BN",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "অফিস সময়: রবি-বৃহস্পতি, সকাল ৯টা-বিকাল ৫টা",
        "অফিস সময় (বাংলা)",
        "Office hours (Bangla)",
        "হোমপেজের যোগাযোগ অংশে দেখায়। খালি হলে দেখায় না।",
        "Shown in the homepage's contact part. Empty: not shown.",
    ),
    _d(
        "CITY_OFFICE_HOURS_EN",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "Office hours: Sun-Thu, 9 am-5 pm",
        "অফিস সময় (ইংরেজি)",
        "Office hours (English)",
        "হোমপেজের ইংরেজি যোগাযোগ অংশে দেখায়। খালি হলে দেখায় না।",
        "Shown in the English contact block of the homepage. Empty: not shown.",
    ),
    _d(
        "CITY_LOGO",
        "DSCC",
        _DSCC_CITY,
        TEXT,
        "",
        "লোগো",
        "Logo",
        "আপলোড করা ছবির ফাইল। খালি হলে সিস্টেমের নিজস্ব লোগো ব্যবহার হয়।",
        "The uploaded image file. Empty: the bundled logo is used.",
    ),
    _d(
        "MAP_CENTER_LAT",
        "DSCC",
        _DSCC_CITY,
        DECIMAL,
        "23.72",
        "মানচিত্রের কেন্দ্র (অক্ষাংশ)",
        "Map centre (latitude)",
        "মানচিত্র খোলার সময় যে জায়গা মাঝখানে থাকে, তার অক্ষাংশ।",
        "Latitude of the point a map is centred on when it opens.",
        minimum=-90,
        maximum=90,
    ),
    _d(
        "MAP_CENTER_LNG",
        "DSCC",
        _DSCC_CITY,
        DECIMAL,
        "90.41",
        "মানচিত্রের কেন্দ্র (দ্রাঘিমাংশ)",
        "Map centre (longitude)",
        "মানচিত্র খোলার সময় যে জায়গা মাঝখানে থাকে, তার দ্রাঘিমাংশ।",
        "Longitude of the point a map is centred on when it opens.",
        minimum=-180,
        maximum=180,
    ),
    _d(
        "MAP_DEFAULT_ZOOM",
        "DSCC",
        _DSCC_CITY,
        INT,
        12,
        "মানচিত্রের ডিফল্ট জুম",
        "Map default zoom",
        "মানচিত্র শুরুতে কতটা কাছে থেকে দেখায়; বড় সংখ্যা মানে কাছে।",
        "How close a map starts; a larger number is closer.",
        minimum=3,
        maximum=19,
    ),
    _d(
        "LIFE_WARNING_DAYS",
        "DSCC",
        _DSCC_REG,
        JSON,
        [90, 30],
        "আয়ুষ্কাল শেষের সতর্কতা (কত দিন আগে)",
        "End-of-life warnings (days before)",
        "যানের অর্থনৈতিক আয়ুষ্কাল শেষ হওয়ার আগে প্রতিটি সংখ্যায় একবার মালিককে জানানো হয়।",
        "The owner is told once at each number before the vehicle's economic life ends.",
        item="int",
    ),
    _d(
        "REJECT_REASON_MIN_CHARS",
        "DSCC",
        _DSCC_REG,
        INT,
        20,
        "প্রত্যাখ্যানের কারণের সর্বনিম্ন দৈর্ঘ্য (অক্ষর)",
        "Shortest reason for a rejection (characters)",
        "আবেদন বা কমিটির সিদ্ধান্তে প্রত্যাখ্যানের কারণ এর চেয়ে ছোট হলে গ্রহণ করা হয় না।",
        "A shorter reason is refused when an officer or a committee rejects an application.",
        minimum=1,
        maximum=500,
    ),
    _d(
        "INPUT_LANGUAGE",
        "DSCC",
        _DSCC_REG,
        CHOICE,
        "BN_ONLY",
        "ইনপুটের ভাষা",
        "Input language",
        "বাংলা-ওনলি হলে বাংলা ঘরে ইংরেজি অক্ষর নেওয়া হয় না।",
        "BN_ONLY refuses Latin letters in the Bangla fields of the application form.",
        choices=("BN_ONLY", "BN_EN"),
    ),
    _d(
        "DOC_MIN_WIDTH_PX",
        "DSCC",
        _DSCC_REG,
        INT,
        600,
        "নথির ছবির সর্বনিম্ন প্রস্থ (পিক্সেল)",
        "Document photo minimum width (pixels)",
        "এনআইডি কপি ও ছবি এর চেয়ে ছোট হলে গ্রহণ করা হয় না।",
        "An NID copy or photo smaller than this is refused.",
        minimum=100,
        maximum=5000,
    ),
    _d(
        "DOC_MIN_HEIGHT_PX",
        "DSCC",
        _DSCC_REG,
        INT,
        400,
        "নথির ছবির সর্বনিম্ন উচ্চতা (পিক্সেল)",
        "Document photo minimum height (pixels)",
        "এনআইডি কপি ও ছবি এর চেয়ে ছোট হলে গ্রহণ করা হয় না।",
        "An NID copy or photo smaller than this is refused.",
        minimum=100,
        maximum=5000,
    ),
    _d(
        "SIGNATURE_MIN_WIDTH_PX",
        "DSCC",
        _DSCC_REG,
        INT,
        200,
        "স্বাক্ষরের ছবির সর্বনিম্ন প্রস্থ (পিক্সেল)",
        "Signature image minimum width (pixels)",
        "",
        "",
        minimum=50,
        maximum=5000,
    ),
    _d(
        "SIGNATURE_MIN_HEIGHT_PX",
        "DSCC",
        _DSCC_REG,
        INT,
        60,
        "স্বাক্ষরের ছবির সর্বনিম্ন উচ্চতা (পিক্সেল)",
        "Signature image minimum height (pixels)",
        "",
        "",
        minimum=20,
        maximum=5000,
    ),
    _d(
        "DOC_BLUR_MIN_SCORE",
        "DSCC",
        _DSCC_REG,
        INT,
        20,
        "ঝাপসা ছবির সীমা (স্কোর)",
        "Blur limit (sharpness score)",
        "এনআইডি কপি ও ছবির তীক্ষ্ণতার স্কোর এর নিচে হলে ঝাপসা বলে সতর্ক করা হয় (শূন্য মানে পরীক্ষা বন্ধ)।",
        "An NID copy or photo whose sharpness score is below this is flagged as blurred "
        "(0 switches the check off).",
        minimum=0,
        maximum=1000,
    ),
    _d(  # X17
        "KEEP_ORIGINAL_UPLOADS",
        "DSCC",
        _DSCC_REG,
        BOOL,
        False,
        "ছবির মূল ফাইল রাখা",
        "Keep the original of an uploaded photo",
        "ছবি ও স্বাক্ষর জমার সময় ছোট করে JPEG করা হয়। চালু থাকলে মূল ফাইলও থাকে (বন্ধ ভালো)।",
        "A photo or signature is fitted and saved as a JPEG when it is attached. When on, the "
        "original file is kept too (off is better: it saves space).",
    ),
    _d(
        "NID_OCR_HINT",
        "DSCC",
        _DSCC_REG,
        BOOL,
        False,
        "এনআইডি কপি থেকে নম্বর পড়ার ইঙ্গিত (ওসিআর)",
        "NID number hint from the NID copy (OCR)",
        "চালু করলেও এখন কোনো ওসিআর ইঞ্জিন নেই; পরে যুক্ত হবে।",
        "No OCR engine is installed yet, so this has no effect until one is added.",
    ),
    # ---- X9.1 H.4 (4): the chassis limits are the **manufacturer's** own settings. They sat in
    # the registration group, so they showed under the Registration tab while the code that reads
    # them (manufacturing, fleet) lives in the Manufacturer module. The value is untouched; only
    # the group — and with it the tab and the permission — moves.
    _d(
        "CHASSIS_MAX_SPEED_LIMITER_KMH",
        "DSCC",
        _DSCC_CHASSIS,
        DECIMAL,
        "25",
        "গতি সীমাবদ্ধকের সর্বোচ্চ রেটিং (কিমি/ঘণ্টা)",
        "Highest speed limiter rating (km/h)",
        "প্রস্তুতকারক এর চেয়ে বেশি রেটিংয়ের চেসিস জমা দিতে পারবে না।",
        "A manufacturer cannot submit a chassis whose speed limiter is rated higher.",
    ),
    _d(
        "CHASSIS_MAX_HORN_DB",
        "DSCC",
        _DSCC_CHASSIS,
        DECIMAL,
        "40",
        "হর্নের সর্বোচ্চ রেটিং (ডেসিবেল)",
        "Highest horn rating (dB)",
        "প্রস্তুতকারক এর চেয়ে বেশি রেটিংয়ের চেসিস জমা দিতে পারবে না।",
        "A manufacturer cannot submit a chassis whose horn is rated higher.",
    ),
    _d(
        "CHASSIS_FAILED_ATTEMPTS_FREEZE",
        "DSCC",
        _DSCC_CHASSIS,
        INT,
        5,
        "কতবার ভুল যাচাইয়ে চেসিস স্থগিত হবে",
        "Failed chassis checks that freeze a chassis",
        "নাগরিক একই চেসিসে এতবার ভুল বিক্রয় কোড দিলে চেসিসটি স্থগিত হয়।",
        "A chassis is frozen after this many wrong sale codes from citizens.",
        minimum=1,
        maximum=100,
    ),
    _d(
        "CHASSIS_FAILED_WINDOW_HOURS",
        "DSCC",
        _DSCC_CHASSIS,
        INT,
        24,
        "ভুল যাচাই গণনার সময়সীমা (ঘণ্টা)",
        "Window for counting failed chassis checks (hours)",
        minimum=1,
        maximum=720,
    ),
    _d(
        "CHASSIS_SALE_CODE_LENGTH",
        "DSCC",
        _DSCC_CHASSIS,
        INT,
        10,
        "বিক্রয় কোডের দৈর্ঘ্য",
        "Length of a chassis sale code",
        minimum=8,
        maximum=20,
    ),
    _d(
        "CHASSIS_SALE_CODE_MIN_LENGTH",
        "DSCC",
        _DSCC_CHASSIS,
        INT,
        6,
        "হাতে লেখা বিক্রয় কোডের সর্বনিম্ন দৈর্ঘ্য",
        "Shortest sale code typed by hand",
        "কর্মকর্তা নিজে কোড লিখলে এর চেয়ে ছোট কোড গ্রহণ করা হয় না।",
        "A sale code an officer types may not be shorter than this.",
        minimum=6,
        maximum=20,
    ),
    _d(
        "CHASSIS_PROTECT_SALE_CODE",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "বিক্রয় কোড বাধ্যতামূলক",
        "Sale code is required",
        "চালু থাকলে আবেদনকারীকে বিক্রয় কোড দিতে হয় (বা NID-তে নথিভুক্ত ক্রেতা হতে "
        "হয়)। বন্ধ থাকলে শুধু চেসিস নম্বরে চেসিস পাওয়া যায়।",
        "When on, the applicant must give the one-time sale code (or be the buyer "
        "recorded by NID). When off, a chassis is found by its number only.",
        extra={"protection": True},
    ),
    _d(
        "CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "ভুল কোডে চেসিস স্থগিত",
        "Freeze a chassis after wrong sale codes",
        "চালু থাকলে বারবার ভুল বিক্রয় কোড দিলে চেসিস স্থগিত হয়। বিক্রয় কোড চালু থাকলেই কাজ করে।",
        "When on, repeated wrong sale codes freeze the chassis. Works only while the "
        "sale code is on.",
        extra={"protection": True, "depends_on": "CHASSIS_PROTECT_SALE_CODE"},
    ),
    _d(
        "CHASSIS_PROTECT_FREEZE_ON_DUPLICATE",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "সদৃশ নম্বরে চেসিস স্থগিত",
        "Freeze a chassis on a duplicate number",
        "চালু থাকলে অন্য যানবাহনের চেসিস বা মোটর নম্বর মিললে চেসিস স্থগিত হয়। বন্ধ "
        "থাকলেও সদৃশ নম্বর চিহ্নিত হয় এবং দ্বিতীয় যানবাহন কখনো তৈরি হয় না।",
        "When on, an application whose chassis or motor number already belongs to "
        "another vehicle freezes the chassis. When off, the duplicate is still flagged "
        "and never creates a second vehicle.",
        extra={"protection": True},
    ),
    _d(
        "CHASSIS_PROTECT_QUOTA",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "মডেল লাইসেন্সের কোটা",
        "Model licence quota",
        "চালু থাকলে প্রস্তুতকারকের প্রতিটি চেসিস মডেল লাইসেন্সের কোটার একটি স্থান নেয় "
        "এবং কোটা শেষ হলে আর তোলা যায় না। বন্ধ থাকলে কোটা গণনা ও দেখানো হয়, কিন্তু "
        "সীমা মানা হয় না।",
        "When on, each chassis a manufacturer enters takes one place of the model "
        "licence quota and entry stops when it is full. When off, the quota is still "
        "counted and shown but not enforced.",
        extra={"protection": True},
    ),
    _d(
        "CHASSIS_PROTECT_COMPONENTS",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "যন্ত্রাংশের নম্বর ও প্লেটের ছবি",
        "Component serials and plate photo",
        "চালু থাকলে চেসিস তোলার সময় মোটর, কন্ট্রোলার, ব্যাটারি ও স্পিডোমিটারের নম্বর এবং চেসিস প্লেটের ছবি লাগে।",
        "When on, motor, controller, battery and speedometer serials and the chassis "
        "plate photo are required at entry.",
        extra={"protection": True},
    ),
    _d(
        "CHASSIS_PROTECT_MANUFACTURER_LICENCE",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "প্রস্তুতকারকের লাইসেন্স বৈধ",
        "Manufacturer's licence must be valid",
        "চালু থাকলে প্রস্তুতকারকের লাইসেন্স বৈধ না হলে তার চেসিস বাছাই করা যায় না।",
        "When on, a chassis can be picked only if its manufacturer's licence is valid.",
        extra={"protection": True},
    ),
    _d(
        "CHASSIS_PROTECT_INSPECTION_SERIALS",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "পরিদর্শনে যন্ত্রাংশের নম্বর মেলানো",
        "Part numbers matched at inspection",
        "চালু থাকলে পরিদর্শক প্রতিটি নথিভুক্ত নম্বরের জন্য মিলেছে/মেলেনি জানাবেন; না মিললে পরিদর্শন ব্যর্থ হয়।",
        "When on, the inspector answers match / differs for each recorded part number "
        "and a mismatch fails the inspection.",
        extra={"protection": True},
    ),
    _d(
        "CHASSIS_PROTECT_CHIP",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "চেসিস চিপ পরীক্ষা",
        "Chassis chip check",
        "চালু থাকলে চেসিস তোলার সময় চিপ লাগে এবং পরিদর্শনে চিপ পড়ে মিলাতে হয়। বন্ধ "
        "থাকলে চিপ থাকলে দেখানো হয়, কিন্তু না থাকলে বা না পড়লে আটকায় না।",
        "When on, the chip is required at chassis entry and must be read and match at "
        "inspection. When off, a chip that is present is still shown but a missing or "
        "unread chip does not block.",
        extra={"protection": True},
    ),
    _d(
        "CHASSIS_ALLOW_UNKNOWN",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        False,
        "চেসিস তালিকায় নেই এমন নম্বর অনুমোদন",
        "Allow chassis numbers that are not in the system",
        "চালু থাকলে আবেদনকারী তালিকায় নেই এমন চেসিস নম্বর নিজে লিখে আবেদন করতে পারেন; "
        "আবেদনে লাল চিহ্ন থাকে এবং অনুমোদনকারী শেষে সিদ্ধান্ত নেন।",
        "When on, an applicant may type a chassis number that is not in the master; the "
        "application carries a red flag and the approver decides at the end.",
    ),
    # ---- X9.1 H.4 (4): the refund switches are read by finance/refunds.py, so they belong to the
    # Finance module — the same move as the chassis limits above.
    _d(
        "REFUND_ENABLED_TREASURY",
        "DSCC",
        _DSCC_REFUND,
        BOOL,
        False,
        "সরকারি কোষাগারের ফি ফেরত চালু",
        "Refunds of the treasury's fees on",
        "বন্ধ থাকলে কোষাগারের (যেমন ফিটনেস) ফি ফেরতের অনুরোধ নেওয়া হয় না।",
        "While off, no refund can be asked for a fee the Government treasury received.",
    ),
    _d(
        "REFUND_REQUIRES_TWO_PEOPLE",
        "DSCC",
        _DSCC_REFUND,
        BOOL,
        True,
        "ফেরত: দুই জন লাগবে",
        "Refunds need two people",
        "চালু থাকলে যিনি সিদ্ধান্ত দেন তিনি টাকা ফেরত দেওয়া নথিভুক্ত করতে পারবেন না।",
        "When on, the person who decided a refund cannot also record paying it out.",
    ),
    _d(
        "REG_FEE_DEADLINE_DAYS",
        "DSCC",
        _DSCC_REG,
        INT,
        0,
        "নিবন্ধন ফি জমার সময়সীমা (দিন)",
        "Registration-fee deadline (days)",
        "শূন্য মানে কোনো সময়সীমা নেই।",
        "0 means no deadline.",
        minimum=0,
        maximum=365,
    ),
    _d(
        "REG_FEE_REMINDER_DAYS",
        "DSCC",
        _DSCC_REG,
        INT,
        3,
        "নিবন্ধন ফি স্মরণ (দিন আগে)",
        "Registration-fee reminder (days before)",
        minimum=0,
        maximum=365,
    ),
    _d(
        "REG_FEE_AUTO_CANCEL",
        "DSCC",
        _DSCC_REG,
        BOOL,
        False,
        "সময়সীমা পেরোলে স্বয়ংক্রিয় বাতিল",
        "Cancel automatically after the deadline",
    ),
    _d(
        "STRAIGHT_THROUGH_TO_CRO",
        "DSCC",
        _DSCC_REG,
        BOOL,
        False,
        "যাচাই ছাড়াই সরাসরি সিআরও-র কাছে",
        "Send straight to the CRO when everything is verified",
        "চালু থাকলে নথি ও এনআইডি যাচাই হয়ে গেলে যাচাই ধাপ বাদ যায়।",
        "When on, the DSCC verification step is skipped if documents and NID are already verified.",
    ),
    _d(
        "PLATE_TEMPLATE",
        "DSCC",
        _DSCC_REG,
        CHOICE,
        "DSCC",
        "প্লেটের টেমপ্লেট",
        "Plate template",
        "ডিএসসিসি হলুদ প্লেট (ডিফল্ট) বা গেজেটের ফরম-৩: অঞ্চলের রঙে সাদা লেখা, ই-রিকশা, কিউআর।",
        "The DSCC yellow plate (default) or the Gazette Form-3: white text on the zone colour, "
        "E-RICKSHAW, QR.",
        choices=("DSCC", "FORM3"),
    ),
    _d(
        "ZONE_SOURCE",
        "DSCC",
        _DSCC_REG,
        CHOICE,
        "GARAGE",
        "প্লেটের অঞ্চলের উৎস",
        "Zone source for the plate",
        "গ্যারেজ (ডিফল্ট) বা মালিকের ঠিকানা।",
        "The garage's zone (default) or the owner's address.",
        choices=("GARAGE", "OWNER_ADDRESS"),
    ),
    _d(
        "FORM_EXPIRY_DAYS",
        "DSCC",
        _DSCC_REG,
        INT,
        0,
        "ফরম কেনার পর মেয়াদ (দিন)",
        "Form validity after purchase (days)",
        "শূন্য মানে মেয়াদ নেই।",
        "0 means the form never expires.",
        minimum=0,
        maximum=3650,
    ),
    _d(
        "DECISION_WARN_DAYS",
        "DSCC",
        _DSCC_REG,
        JSON,
        [15, 7, 5],
        "সিদ্ধান্তের সময়সীমার সতর্কতা (কার্যদিবস বাকি)",
        "Decision deadline warnings (working days left)",
        "সিদ্ধান্তের ঘড়িতে (নিয়ম DECISION_SLA_WD) কত কার্যদিবস বাকি থাকলে সতর্ক করা হবে।",
        "Working days left on the decision clock (rule DECISION_SLA_WD) at which a warning "
        "goes out.",
        item="int",
        minimum=1,
        maximum=30,
    ),
    _d(
        "DECISION_ESCALATE_ON_DUE",
        "DSCC",
        _DSCC_REG,
        BOOL,
        False,
        "সিদ্ধান্তের সময়সীমা পেরোলে সতর্কবার্তা",
        "Alarm when the decision deadline has passed",
        "চালু থাকলে সিদ্ধান্তের সময়সীমা (নিয়ম DECISION_SLA_WD) পেরোনো আবেদনের জন্য "
        "সিআরও ও প্রশাসককে জানানো হয়।",
        "When on, the CRO and the administrators hear of an application past its decision "
        "deadline (rule DECISION_SLA_WD).",
    ),
    _d(  # X18 (decided 2026-12-22): which statuses a citizen does not see
        "CITIZEN_HIDDEN_STATES",
        "DSCC",
        _DSCC_CIT,
        JSON,
        [],
        "নাগরিকের কাছে লুকানো আবেদনের অবস্থা",
        "Application statuses hidden from citizens",
        "প্রতি লাইনে একটি অবস্থার কোড (যেমন AWAITING_COUNTERSIGN)। লুকানো অবস্থায় নাগরিক সর্বশেষ "
        "দৃশ্যমান অবস্থা দেখেন। যেসব অবস্থায় নাগরিকের কিছু করার থাকে (ফি, ফেরত, খসড়া) তা লুকানো যায় না।",
        "One status code per line (for example AWAITING_COUNTERSIGN). While an application is in a "
        "hidden status the citizen sees the last visible one. A status where the citizen has "
        "something to do (a fee, a return, a draft) can never be hidden.",
    ),
    _d(
        "CITIZEN_NEUTRAL_REFUSAL_TEXT_BN",
        "DSCC",
        _DSCC_CIT,
        TEXT,
        "এই তথ্য দিয়ে আবেদন এগোনো যাচ্ছে না। সাহায্যের জন্য ডিএসসিসি অফিসে যোগাযোগ করুন।",
        "নাগরিককে নিরপেক্ষ প্রত্যাখ্যানের বার্তা (বাংলা)",
        "Neutral refusal to a citizen (Bangla)",
        "অন্য কোনো ব্যক্তি, যানবাহন বা রেকর্ড আছে কি না তা বলতে পারে এমন প্রতিটি প্রত্যাখ্যানে দেখানো হয়।",
        "Shown for every refusal that could tell a citizen whether a person, vehicle or record "
        "exists.",
    ),
    _d(
        "CITIZEN_NEUTRAL_REFUSAL_TEXT_EN",
        "DSCC",
        _DSCC_CIT,
        TEXT,
        "The application cannot go ahead with this information. Please contact the DSCC office.",
        "নাগরিককে নিরপেক্ষ প্রত্যাখ্যানের বার্তা (ইংরেজি)",
        "Neutral refusal to a citizen (English)",
        "বাংলা বার্তার ইংরেজি রূপ; একই সব ক্ষেত্রে দেখানো হয়।",
        "The English form of the Bangla text, shown in the same cases.",
    ),
    _d(
        "CITIZEN_ACCOUNT_CHANGES_PER_HOUR",
        "DSCC",
        _DSCC_CIT,
        INT,
        60,
        "নাগরিক অ্যাকাউন্টে ঘণ্টায় পরিবর্তনের সীমা (প্রতি কর্মকর্তা)",
        "Citizen-account changes per hour (per officer)",
        "একজন কর্মকর্তা এক ঘণ্টায় নাগরিক অ্যাকাউন্টে যতগুলো পরিবর্তন করতে পারবেন।",
        "How many changes to citizen accounts one officer may make in an hour (X9.3).",
        minimum=1,
        maximum=1000,
    ),
    _d(
        "CITIZEN_CAN_SEE_FORM4",
        "DSCC",
        _DSCC_CIT,
        BOOL,
        True,
        "নাগরিক ফিটনেস সনদ (ফরম-চার) দেখতে পারবেন",
        "Citizen can see Form-4",
    ),
    _d(
        "CITIZEN_CAN_DOWNLOAD_CARD",
        "DSCC",
        _DSCC_CIT,
        BOOL,
        False,
        "নাগরিক নিবন্ধন কার্ড ডাউনলোড করতে পারবেন",
        "Citizen can download the registration card",
    ),
    _d(
        "CITIZEN_CAN_DOWNLOAD_BLUEBOOK",
        "DSCC",
        _DSCC_CIT,
        BOOL,
        False,
        "নাগরিক ব্লু-বুক ডাউনলোড করতে পারবেন",
        "Citizen can download the Blue Book",
    ),
    _d(
        "SERVICE_DOCS_FREE",
        "DSCC",
        _DSCC_CIT,
        BOOL,
        True,
        "সেবার নতুন নথি বিনামূল্যে",
        "New documents after a service are free",
    ),
    _d(
        "DRIVER_LICENCE_REQUIRED_ITEMS",
        "DSCC",
        _DSCC_LIC,
        JSON,
        [],
        "চালক লাইসেন্সের বাধ্যতামূলক বিষয়",
        "Mandatory items for the driver licence",
        "খালি মানে কিছুই বাধ্যতামূলক নয়।",
        "Empty means nothing is mandatory.",
        item="text",
        choices=(
            "photo",
            "nid",
            "training_certificate",
            "medical_certificate",
            "training",
        ),
    ),
    _d(
        "DRIVER_LICENCE_VALIDITY_MONTHS",
        "DSCC",
        _DSCC_LIC,
        INT,
        12,
        "চালক লাইসেন্সের মেয়াদ (মাস)",
        "Driver licence validity (months)",
        minimum=1,
        maximum=60,
    ),
    # ---- X3.1: the shared licence record (licensing). Numbers and validity per kind
    # (REVISION_X §7); a MODEL licence is valid as long as its company licence, so it has no
    # validity of its own.
    *(
        _d(
            f"LICENCE_NUMBER_PATTERN_{_kind}",
            "DSCC",
            _DSCC_LIC,
            TEXT,
            _pattern,
            f"{_bn}: নম্বরের বিন্যাস",
            f"{_en}: number pattern",
            "{CITY} = শহরের কোড, {YYYY} = বছর, {SEQ:n} = n অঙ্কের ক্রমিক (৩ থেকে ৯)। বড় হাতের "
            "অক্ষর, অঙ্ক, - ও /। বছর থাকলে প্রতি বছর ১ থেকে গোনা হয়। আগের নম্বর বদলায় না।",
            "{CITY} = city code, {YYYY} = year, {SEQ:n} = a counter of n digits (3 to 9). Capital "
            "letters, digits, - and /. With a year the counter starts at 1 every year. Numbers "
            "already issued do not change.",
            pattern=r"(?=.*\{SEQ:[3-9]\})(?!.*\{SEQ:.*\{SEQ:)(?:[A-Z0-9/\-]|\{(?:CITY|YYYY|SEQ:[3-9])\}){4,60}",
            required=True,
        )
        for _kind, _pattern, _bn, _en in (
            (
                "MANUFACTURER",
                "{CITY}-MFL-{YYYY}-{SEQ:5}",
                "প্রস্তুতকারক লাইসেন্স",
                "Manufacturer licence",
            ),
            ("MODEL", "{CITY}-MDL-{YYYY}-{SEQ:5}", "মডেল অনুমোদন", "Model approval"),
            ("LEARNER", "{CITY}-LRN-{YYYY}-{SEQ:6}", "শিক্ষানবিশ অনুমতিপত্র", "Learner permit"),
            ("DRIVING", "{CITY}-DL-{YYYY}-{SEQ:6}", "ড্রাইভিং লাইসেন্স", "Driving licence"),
            ("GARAGE", "{CITY}-GRL-{YYYY}-{SEQ:5}", "গ্যারেজ লাইসেন্স", "Garage licence"),
            (
                "CHARGING",
                "{CITY}-CPL-{YYYY}-{SEQ:5}",
                "চার্জিং পয়েন্ট লাইসেন্স",
                "Charging point licence",
            ),
        )
    ),
    *(
        _d(
            f"LICENCE_VALIDITY_{_kind}",
            "DSCC",
            _DSCC_LIC,
            TEXT,
            _validity,
            f"{_bn}: মেয়াদ",
            f"{_en}: validity",
            "সংখ্যা ও একক: M = মাস, D = দিন (যেমন 12M, 90D)। শেষ দিনটি শুরুর তারিখ থেকে গুনে আগের দিন।",
            "A number and a unit: M = months, D = days (for example 12M, 90D). The last valid day "
            "is the day before the same date after that time.",
            pattern=r"[1-9][0-9]{0,3}[MD]",
            required=True,
        )
        for _kind, _validity, _bn, _en in (
            ("MANUFACTURER", "12M", "প্রস্তুতকারক লাইসেন্স", "Manufacturer licence"),
            ("LEARNER", "90D", "শিক্ষানবিশ অনুমতিপত্র", "Learner permit"),
            ("DRIVING", "60M", "ড্রাইভিং লাইসেন্স", "Driving licence"),
            ("GARAGE", "12M", "গ্যারেজ লাইসেন্স", "Garage licence"),
            ("CHARGING", "12M", "চার্জিং পয়েন্ট লাইসেন্স", "Charging point licence"),
        )
    ),
    # ---- X3.2: the documents each licence application must carry (keys of
    # ``workflow.required_documents.LICENCE_DOCUMENTS``; the others are optional)
    *(
        _d(
            f"LICENCE_DOCS_{_type}",
            "DSCC",
            _DSCC_LIC,
            JSON,
            _docs,
            f"{_bn}: বাধ্যতামূলক নথি",
            f"{_en}: required documents",
            "তালিকার নথি ছাড়া আবেদন জমা দেওয়া যায় না; অন্যগুলো ঐচ্ছিক।",
            "An application cannot be submitted without the listed documents; the rest are "
            "optional.",
            item="text",
            choices=_LICENCE_DOC_KEYS,
        )
        for _type, _docs, _bn, _en in (
            (
                "MANUFACTURER_LICENCE",
                [
                    "nid_copy",
                    "trade_licence",
                    "tin_certificate",
                    "bin_certificate",
                    "company_registration",
                    "premises_deed",
                    "fire_safety",
                    "environment_clearance",
                    "product_brochure",
                    "quality_control_plan",
                    "battery_takeback",
                    "model_photo_front",
                    "model_photo_back",
                    "model_photo_left",
                    "model_photo_right",
                ],
                "প্রস্তুতকারক লাইসেন্সের আবেদন",
                "Manufacturer licence application",
            ),
            (
                "MODEL_APPROVAL",
                ["model_specification", "buet_clearance"],
                "মডেল অনুমোদনের আবেদন",
                "Model approval application",
            ),
            (
                "DRIVING_LICENCE",
                ["nid_copy", "photo", "medical_certificate"],
                "ড্রাইভিং লাইসেন্সের আবেদন",
                "Driving licence application",
            ),
            (
                "GARAGE_LICENCE",
                [
                    "nid_copy",
                    "trade_licence",
                    "premises_deed",
                    "fire_safety",
                    # X7.1: the four photos the officer compares with the site on the visit: the
                    # garage's own two, and the charging station's two (the latter are required
                    # only when the application asks for a charging point)
                    "garage_photo_front",
                    "garage_photo_inside",
                    "garage_photo_chargers",
                    "garage_photo_meter",
                    # the charging station's own papers (required only when it is ticked)
                    "electricity_meter",
                    "government_approval",
                ],
                "গ্যারেজ/চার্জিং লাইসেন্সের আবেদন",
                "Garage/charging licence application",
            ),
            ("LICENCE_RENEWAL", [], "লাইসেন্স নবায়নের আবেদন", "Licence renewal application"),
        )
    ),
    # ---- X6.1: the driving licence module's own settings (the learner permit application)
    _d(
        "DL_MIN_AGE",
        "DSCC",
        _DSCC_DRV,
        INT,
        18,
        "ড্রাইভিং লাইসেন্সের ন্যূনতম বয়স",
        "Minimum age for the driving licence",
        "এই বয়সের নিচে ড্রাইভিং লাইসেন্সের আবেদন গ্রহণ করা হয় না।",
        "An application for the driving licence is refused below this age.",
        minimum=16,
        maximum=40,
    ),
    _d(
        "DL_REQUIRE_EDUCATION",
        "DSCC",
        _DSCC_DRV,
        BOOL,
        False,
        "শিক্ষাগত যোগ্যতার সার্টিফিকেট বাধ্যতামূলক",
        "Education certificate required",
        "চালু থাকলে আবেদনের সঙ্গে শিক্ষাগত যোগ্যতার সার্টিফিকেট লাগবে; বন্ধ থাকলে ঐচ্ছিক।",
        "When on, the application must carry an education certificate; when off it is optional.",
    ),
    _d(
        "DL_REQUIRE_TRAINING",
        "DSCC",
        _DSCC_DRV,
        BOOL,
        False,
        "প্রশিক্ষণ সার্টিফিকেট বাধ্যতামূলক",
        "Training certificate required",
        "চালু থাকলে আবেদনের সঙ্গে প্রশিক্ষণ সার্টিফিকেট লাগবে; বন্ধ থাকলে ঐচ্ছিক।",
        "When on, the application must carry a training certificate; when off it is optional.",
    ),
    # ---- X6.2: the driving exam (the retake rules)
    _d(
        "DL_RETAKE_WAIT_DAYS",
        "DSCC",
        _DSCC_DRV,
        INT,
        7,
        "পরীক্ষার পুনরায় দেওয়ার অপেক্ষার দিন",
        "Days to wait before a retake",
        "পরীক্ষায় ফেল করার পর পরবর্তী সুযোগের জন্য এত দিন অপেক্ষা করতে হবে।",
        "After a failed exam the applicant must wait this many days for the next attempt.",
        minimum=0,
        maximum=365,
    ),
    _d(
        "DL_MAX_ATTEMPTS",
        "DSCC",
        _DSCC_DRV,
        INT,
        3,
        "সর্বোচ্চ কতবার পরীক্ষা দেওয়া যাবে",
        "Most exam attempts in all",
        "সর্বোচ্চ এতবার পরীক্ষায় অংশ নেওয়া যাবে; এর বেশি হলে আবেদন বাতিল।",
        "The applicant may sit the exam at most this many times; beyond it the application is "
        "rejected.",
        minimum=1,
        maximum=10,
    ),
    _d(
        "DL_MISSED_COUNTS_AS_ATTEMPT",
        "DSCC",
        _DSCC_DRV,
        BOOL,
        True,
        "পরীক্ষায় না আসা একটি সুযোগ গণনা হবে",
        "An absent counts as an attempt",
        "চালু থাকলে পরীক্ষার সময়ে না আসা একটি সুযোগ হিসেবে গণনা হবে।",
        "When on, not coming to the exam counts as one of the attempts.",
    ),
    # ---- X6.3: the driving licence's own lifecycle (the renewal and the assignment rule)
    _d(
        "DL_RENEWAL_REQUIRES_MEDICAL",
        "DSCC",
        _DSCC_DRV,
        BOOL,
        True,
        "লাইসেন্স নবায়নে মেডিকেল সার্টিফিকেট বাধ্যতামূলক",
        "Medical certificate required for a renewal",
        "চালু থাকলে ড্রাইভিং লাইসেন্স নবায়নের আবেদনের সঙ্গে মেডিকেল সার্টিফিকেট লাগবে; বন্ধ থাকলে ঐচ্ছিক।",
        "When on, a driving licence renewal must carry a medical certificate; when off it is "
        "optional.",
    ),
    _d(
        "DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT",
        "DSCC",
        _DSCC_DRV,
        BOOL,
        False,
        "গাড়ির সাথে চালক নিয়োগে ড্রাইভিং লাইসেন্স বাধ্যতামূলক",
        "Driving licence required to assign a driver",
        "চালু থাকলে গাড়ির সাথে চালক নিয়োগ করতে হলে ওই চালকের বৈধ ড্রাইভিং লাইসেন্স থাকতে হবে; "
        "বন্ধ থাকলে লাইসেন্স ছাড়াই নিয়োগ করা যাবে।",
        "When on, a driver may be assigned to a vehicle only with a valid driving licence; when "
        "off, a licence is not needed.",
    ),
    # ---- X3.3: limits the scored checklists read when a run is signed
    # X6.2: this is a **driving** setting — it belongs with the other DL_ settings, not with the
    # committee's. The value it holds is untouched; only the group (a UI grouping) moves.
    _d(
        "DL_EXAM_PASS_PERCENT",
        "DSCC",
        _DSCC_DRV,
        INT,
        60,
        "ড্রাইভিং পরীক্ষার পাস নম্বর (শতকরা, প্রতি অংশে)",
        "Driving exam pass mark (percent, each part)",
        "লিখিত, মৌখিক ও ব্যবহারিক প্রতিটি অংশে অন্তত এত শতাংশ লাগে।",
        "Written, oral and practical must each reach this percent.",
        minimum=1,
        maximum=100,
    ),
    _d(
        "COMMITTEE_QUORUM_PERCENT",
        "DSCC",
        _DSCC_LIC,
        INT,
        50,
        "কমিটির কোরাম (সদস্যদের শতকরা)",
        "Committee quorum (percent of the members)",
        "সভাপতি সিদ্ধান্ত দেওয়ার আগে অন্তত এত শতাংশ সদস্যের ভোট লাগে।",
        "At least this percent of the members must have voted before the chair can decide.",
        minimum=1,
        maximum=100,
    ),
    _d(
        "MODEL_APPROVAL_REQUIRES_VISIT",
        "DSCC",
        _DSCC_LIC,
        BOOL,
        False,
        "নতুন মডেল অনুমোদনে কারখানা পরিদর্শন লাগবে",
        "A new model approval needs a factory visit",
        "চালু থাকলে অতিরিক্ত মডেল অনুমোদনের আগে কারখানা পরিদর্শন ও তার চেকলিস্ট লাগে; সংখ্যা বাড়াতে লাগে না।",
        "On: an additional model needs a factory visit and its checklist before approval. A quota "
        "increase never does.",
    ),
    _d(
        "MFR_ISSUE_STEP_ENABLED",
        "DSCC",
        _DSCC_LIC,
        BOOL,
        True,
        "প্রস্তুতকারক লাইসেন্স কর্মকর্তা ইস্যু করবেন",
        "An officer issues a manufacturer licence",
        "চালু থাকলে ফি পরিশোধের পর ক্ষমতাপ্রাপ্ত কর্মকর্তা ইস্যু করেন; বন্ধ থাকলে পরিশোধেই ইস্যু হয়।",
        "On: after the fee an authorised officer issues it. Off: the payment issues it.",
    ),
    _d(
        "SPEEDOMETER_TOLERANCE_PERCENT",
        "DSCC",
        _DSCC_LIC,
        INT,
        10,
        "স্পিডোমিটার রিডিংয়ের অনুমোদিত ব্যবধান (শতকরা)",
        "Speedometer reading tolerance (percent)",
        "মডেল পরীক্ষায় ১৫ ও ২৫ কিমি/ঘণ্টায় রিডিং এই ব্যবধানের মধ্যে থাকতে হবে।",
        "In the model test the readings at 15 and 25 km/h must be within this tolerance.",
        minimum=0,
        maximum=100,
    ),
    _d(
        "LICENCE_REMINDER_DAYS",
        "DSCC",
        _DSCC_LIC,
        JSON,
        [30, 7, 1],
        "লাইসেন্সের মেয়াদ শেষের অনুস্মারক (কত দিন আগে)",
        "Licence expiry reminders (days before)",
        "প্রতিটি সংখ্যায় লাইসেন্সধারীকে একবার জানানো হয়।",
        "The holder is told once at each number.",
        item="int",
        minimum=1,
        maximum=365,
    ),
    _d(
        "GARAGE_BLOCK_AT_CAPACITY",
        "DSCC",
        _DSCC_GAR,
        BOOL,
        True,
        "পূর্ণ গ্যারেজে যানবাহন সংযুক্তি বন্ধ রাখুন",
        "Block vehicle assignment when a garage is at capacity",
        "চালু থাকলে ধারণক্ষমতা পূর্ণ গ্যারেজে নতুন যানবাহন সংযুক্ত করা যায় না।",
        "When on, a garage at capacity cannot be assigned a new primary vehicle.",
    ),
    # ---- X2.6: per-NID limits of the licences (person.nid_limits). The e-rickshaw limit is the
    # regulatory rule MAX_REG_PER_NID (Rules page), not a setting.
    *(
        _x
        for _kind, _bn, _en in (
            ("DRIVING", "ড্রাইভিং লাইসেন্স", "driving licences"),
            ("GARAGE", "গ্যারেজ লাইসেন্স", "garage licences"),
            ("CHARGING", "চার্জিং স্টেশন লাইসেন্স", "charging station licences"),
            ("MANUFACTURER", "প্রস্তুতকারক লাইসেন্স", "manufacturer licences"),
        )
        for _x in (
            _d(
                f"NID_LIMIT_{_kind}",
                "DSCC",
                _DSCC_NID,
                INT,
                1,
                f"এক এনআইডিতে সর্বোচ্চ {_bn}",
                f"Most {_en} per NID",
                "চালু লাইসেন্স ও খোলা আবেদন মিলিয়ে, সব সিটি কর্পোরেশনে (জাতীয় হাব)।",
                "Active licences and open applications together, in every city corporation "
                "(national hub).",
                minimum=0,
                maximum=100,
            ),
            _d(
                f"NID_LIMIT_{_kind}_MODE",
                "DSCC",
                _DSCC_NID,
                CHOICE,
                "BLOCK",
                f"সীমা পেরোলে ({_bn})",
                f"Over the limit ({_en})",
                "BLOCK: আবেদন নেওয়া হয় না। WARN: আবেদন চলে, কর্মকর্তা সতর্কবার্তা দেখেন।",
                "BLOCK refuses the application; WARN lets it go on with a warning for the officer.",
                choices=("BLOCK", "WARN"),
            ),
        )
    ),
    # ---------------------------------------------------------------- Police
    _d(
        "FITNESS_VALIDITY_MONTHS",
        "POLICE",
        "fitness",
        INT,
        12,
        "ফিটনেসের মেয়াদ (মাস)",
        "Fitness validity (months)",
        minimum=1,
        maximum=60,
    ),
    _d(
        "FITNESS_RENEWAL_REMINDER_DAYS",
        "POLICE",
        "fitness",
        JSON,
        [60, 30, 7],
        "ফিটনেস নবায়নের অনুস্মারক (মেয়াদ শেষের কত দিন আগে)",
        "Fitness renewal reminders (days before expiry)",
        "প্রতিটি সংখ্যায় একবার মালিককে জানানো হয়। সবচেয়ে বড় সংখ্যা থেকেই নবায়নের আবেদন খোলে।",
        "The owner is told once at each number. The largest number is also how early a renewal "
        "may be started.",
        item="int",
    ),
    _d(
        "NID_AUTO_CHECK",
        "POLICE",
        "fitness",
        BOOL,
        True,
        "এনআইডি স্বয়ংক্রিয় যাচাই",
        "Check the NID automatically",
    ),
    _d(
        "REINSPECTION_ALLOWED",
        "POLICE",
        "fitness",
        BOOL,
        False,
        "ব্যর্থ হলে পুনঃপরিদর্শন অনুমোদিত",
        "Re-inspection after a failure allowed",
    ),
    _d(
        "REINSPECTION_MAX",
        "POLICE",
        "fitness",
        INT,
        1,
        "সর্বোচ্চ পুনঃপরিদর্শন",
        "Maximum re-inspections",
        minimum=0,
        maximum=10,
    ),
    _d(
        "REINSPECTION_FEE_AGAIN",
        "POLICE",
        "fitness",
        BOOL,
        True,
        "পুনঃপরিদর্শনে আবার ফি",
        "Charge the fitness fee again for a re-inspection",
    ),
    _d(
        "COUNTERSIGN_SAME_OFFICER_ALLOWED",
        "POLICE",
        "countersign",
        BOOL,
        False,
        "একই কর্মকর্তা পরিদর্শন ও প্রতিস্বাক্ষর করতে পারবেন",
        "The inspector may also countersign",
    ),
    _d(
        "COUNTERSIGN_SAME_DIVISION_ONLY",
        "POLICE",
        "countersign",
        BOOL,
        True,
        "শুধু একই বিভাগের কর্মকর্তা প্রতিস্বাক্ষর করবেন",
        "Only an officer of the same division countersigns",
    ),
    _d(
        "TASK_ASSIGNMENT",
        "POLICE",
        "assignment",
        CHOICE,
        "SHARED_QUEUE",
        "কাজ বণ্টন",
        "Task assignment",
        "যৌথ সারি (দাবি করে নেওয়া) বা সবচেয়ে কম ব্যস্তকে।",
        "A shared queue (claim) or the least busy officer of the division.",
        choices=("SHARED_QUEUE", "LEAST_BUSY"),
    ),
    _d(
        "ESCALATE_ON_SLA",
        "POLICE",
        "assignment",
        BOOL,
        False,
        "সময়সীমা পেরোলে ঊর্ধ্বতনের কাছে",
        "Escalate when the deadline is missed",
    ),
    _d(
        "BOOKING_MODE",
        "POLICE",
        "assignment",
        CHOICE,
        "SLOTS_OR_PROPOSE",
        "পরিদর্শনের সময় বুকিং পদ্ধতি",
        "Inspection booking mode",
        choices=("SLOTS_OR_PROPOSE", "SLOTS_ONLY", "PROPOSE_ONLY"),
    ),
    _d(
        "BOOKING_REMINDER_DAY_HOURS",
        "POLICE",
        "assignment",
        INT,
        24,
        "প্রথম অনুস্মারক (ঘণ্টা আগে)",
        "First booking reminder (hours before)",
        "পরিদর্শনের কত ঘণ্টা আগে প্রথম অনুস্মারক যাবে (২৪ = ১ দিন আগে)।",
        "How many hours before the inspection the first reminder goes out (24 = one day).",
        minimum=1,
        maximum=240,
    ),
    _d(
        "BOOKING_REMINDER_SOON_HOURS",
        "POLICE",
        "assignment",
        INT,
        2,
        "দ্বিতীয় অনুস্মারক (ঘণ্টা আগে)",
        "Second booking reminder (hours before)",
        "পরিদর্শনের কত ঘণ্টা আগে দ্বিতীয় অনুস্মারক যাবে।",
        "How many hours before the inspection the second reminder goes out.",
        minimum=1,
        maximum=48,
    ),
    # ---------------------------------------------------------------- Enforcement (W10.1)
    _d(
        "ENF_REPEAT_WINDOW_DAYS",
        "POLICE",
        "enforcement",
        INT,
        365,
        "পুনরাবৃত্ত অপরাধের সময়সীমা (দিন)",
        "Repeat offence window (days)",
        'একই যানবাহন, চালক বা মালিকের বিরুদ্ধে একই অপরাধ এত দিনের মধ্যে আবার হলে পুনরাবৃত্তির জরিমানা প্রযোজ্য। প্রতিটি অপরাধের জরিমানা পুলিশ সেটিংসের "অপরাধ ও জরিমানা" পাতায়।',  # noqa: E501
        "The same offence again against the same vehicle, driver or owner within this many days uses the repeat fine. Each offence's fines are on the Police settings page 'Offences and fines'.",  # noqa: E501
        minimum=1,
        maximum=3650,
    ),
    _d(
        "ENF_DUPLICATE_WINDOW_MINUTES",
        "POLICE",
        "enforcement",
        INT,
        60,
        "একই ঘটনার মামলা সতর্কতার সময় (মিনিট)",
        "Same-incident warning window (minutes)",
        "একই যানবাহন, চালক বা মালিকের বিরুদ্ধে একই অপরাধে এত মিনিটের ব্যবধানে আরেকটি মামলা থাকলে কর্মকর্তাকে সতর্ক করা হয় এবং নিশ্চিত করতে হয়। শূন্য দিলে সতর্কতা বন্ধ।",  # noqa: E501
        "When the same offence against the same vehicle, driver or owner already has a case within this many minutes, the officer is warned and must confirm. 0 turns the warning off.",  # noqa: E501
        minimum=0,
        maximum=1440,
    ),
    # ---- X4.1 (ADR-X37): who pays, when a fine falls due, and what an unpaid fine blocks
    _d(
        "ENF_DRIVER_PAYS_WHEN_IDENTIFIED",
        "POLICE",
        "enforcement",
        BOOL,
        False,
        "চালক শনাক্ত হলে চালক জরিমানা দেবেন",
        "The identified driver pays the fine",
        "বন্ধ থাকলে যানবাহনের মামলার জরিমানা সবসময় মালিক দেন। চালু থাকলে, মামলায় চালক শনাক্ত করা হলে জরিমানা চালকের নামে হয় এবং মালিক কেবল অবগত হন।",  # noqa: E501
        "Off: the owner always pays a vehicle case. On: when the officer identifies the driver, the fine is billed to the driver and the owner is only informed.",  # noqa: E501
    ),
    _d(
        "ENF_UNPAID_FINE_BLOCKS_SERVICES",
        "POLICE",
        "enforcement",
        BOOL,
        False,
        "অপরিশোধিত জরিমানায় সেবা বন্ধ",
        "An unpaid fine blocks services",
        "চালু থাকলে জরিমানা অপরিশোধিত থাকা অবস্থায় ওই যানবাহন বা ড্রাইভিং লাইসেন্সের নতুন সেবা আবেদন ও নবায়ন গ্রহণ করা হয় না। বার্ষিক নবায়ন ফি পরিশোধ বন্ধ হয় না।",  # noqa: E501
        "On: while a fine is unpaid, new service requests and renewals of that vehicle or driving licence are refused. Paying an annual renewal fee is never blocked.",  # noqa: E501
    ),
    _d(
        "ENF_FINE_DUE_DAYS",
        "POLICE",
        "enforcement",
        INT,
        7,
        "জরিমানা পরিশোধের সময় (দিন)",
        "Days to pay a fine",
        "মামলা দায়েরের কত দিনের মধ্যে জরিমানা পরিশোধ করতে হবে। আগে দায়ের করা মামলার তারিখ বদলায় না।",
        "How many days after filing a fine falls due. Cases already filed keep their date.",
        minimum=1,
        maximum=365,
    ),
    _d(
        "ENF_FINE_REMINDER_DAYS",
        "POLICE",
        "enforcement",
        JSON,
        [3, 0],
        "জরিমানার অনুস্মারক (শেষ তারিখের কত দিন আগে)",
        "Fine reminders (days before the due date)",
        "প্রতিটি সংখ্যায় একবার পরিশোধকারীকে জানানো হয়; ০ মানে শেষ তারিখের দিন।",  # noqa: RUF001
        "The payer is told once at each number; 0 is the due date itself.",
        item="int",
        minimum=0,
        maximum=365,
    ),
    _d(
        "ENF_FINE_OVERDUE_REMINDER_DAYS",
        "POLICE",
        "enforcement",
        JSON,
        [1, 7],
        "বকেয়া জরিমানার অনুস্মারক (শেষ তারিখের কত দিন পরে)",
        "Overdue fine reminders (days after the due date)",
        "প্রতিটি সংখ্যায় একবার পরিশোধকারীকে জানানো হয়।",
        "The payer is told once at each number.",
        item="int",
        minimum=1,
        maximum=365,
    ),
    # ---------------------------------------------------------------- System
    _d(
        "CITIZEN_PORT",
        "SYSTEM",
        "system",
        INT,
        8080,
        "নাগরিক পোর্টাল পোর্ট",
        "Citizen portal port",
        "শুধু তথ্যের জন্য: পোর্ট .env ফাইলে ঠিক হয়, এখানে বদলালে কিছু বদলায় না।",
        "For reference only: the port is set in .env, changing it here changes nothing.",
        minimum=1,
        maximum=65535,
    ),
    _d(
        "OFFICER_PORT",
        "SYSTEM",
        "system",
        INT,
        8090,
        "কর্মকর্তা পোর্টাল পোর্ট",
        "Officer portal port",
        "শুধু তথ্যের জন্য: পোর্ট .env ফাইলে ঠিক হয়, এখানে বদলালে কিছু বদলায় না।",
        "For reference only: the port is set in .env, changing it here changes nothing.",
        minimum=1,
        maximum=65535,
    ),
    _d(  # TEMPORARY (ADR-X93): for demonstrations and manual testing only
        "DEMO_ANY_INSPECTION_DATE",
        "SYSTEM",
        "system",
        BOOL,
        False,
        "ডেমো: যেকোনো তারিখে পরিদর্শন",
        "Demo: inspections on any date",
        "শুধু পরীক্ষার জন্য: অতীতের সময় বুক ও আগাম পরিদর্শন। প্রকৃত সার্ভারে অচল।",
        "Testing only: past times and early visits. No effect in production.",
    ),
    _d(
        "ASSISTANT_ENGINE",
        "SYSTEM",
        "system",
        CHOICE,
        "rule",
        "কর্মকর্তা সহকারীর ইঞ্জিন",
        "Officer assistant engine",
        help_bn="এখন শুধু নিয়মভিত্তিক ইঞ্জিন আছে (কোনো এআই মডেল নয়)। নাগরিক সহকারী সবসময় নিয়মভিত্তিক।",
        help_en="Only the rule engine exists for now (no AI model). "
        "The citizen assistant is always rule-based.",
        choices=("rule",),
    ),
    _d(
        "ASSISTANT_MIN_CONFIDENCE",
        "SYSTEM",
        "system",
        INT,
        45,
        "সহায়কের ন্যূনতম আত্মবিশ্বাস",
        "Help assistant minimum confidence",
        help_bn="0 থেকে 100। এর নিচে সহায়ক বলে 'বুঝতে পারিনি' এবং তিনটি প্রশ্নের প্রস্তাব দেয়।",
        help_en="0 to 100. Below it the assistant says it did not understand.",
        minimum=0,
        maximum=100,
    ),
    _d(
        "ASSISTANT_RATE",
        "SYSTEM",
        "system",
        TEXT,
        "30/min",
        "সহায়কের অনুরোধের হার",
        "Help assistant request rate",
        help_bn="প্রতি ব্যবহারকারী (সাইন ইন না থাকলে প্রতি ঠিকানা); যেমন 30/min, 200/hour।",
        help_en="Per user (per address when not signed in); for example 30/min or 200/hour.",
        pattern=r"[0-9]{1,5}/(sec|min|hour|day)",
        required=True,
    ),
    _d(
        "HOMEPAGE_IMAGE_MAX_MB",
        "SYSTEM",
        "system",
        INT,
        5,
        "হোমপেজের ছবির সর্বোচ্চ আকার (এমবি)",
        "Largest homepage image (MB)",
        help_bn="হোমপেজ ব্যবস্থাপনায় ছবি ও পিডিএফ আপলোডের সীমা।",
        help_en="The limit for an image or a PDF uploaded in Homepage management.",
        minimum=1,
        maximum=20,
    ),
    _d(
        "HOMEPAGE_STATUS_RATE",
        "SYSTEM",
        "system",
        TEXT,
        "10/min",
        "হোমপেজে আবেদনের অবস্থা দেখার হার",
        "Homepage status-check rate",
        help_bn="প্রতি ঠিকানা; যেমন 10/min, 60/hour।",
        help_en="Per address; for example 10/min or 60/hour.",
        pattern=r"[0-9]{1,5}/(sec|min|hour|day)",
        required=True,
    ),
    _d(
        "SMS_ENABLED",
        "SYSTEM",
        "system",
        BOOL,
        True,
        "টেক্সট বার্তা চালু",
        "Text messages on",
        help_bn="বন্ধ করলে কোনো টেক্সট বার্তাই যাবে না (ইমেইল চালু থাকবে)।",
        help_en="When off, no text message is sent at all (e-mail keeps working).",
    ),
    _d(
        "SECURITY_CSP_MODE",
        "SYSTEM",
        "system",
        CHOICE,
        "REPORT_ONLY",
        "কনটেন্ট সিকিউরিটি পলিসি",
        "Content Security Policy",
        help_bn="OFF: কিছুই পাঠানো হয় না। REPORT_ONLY: ব্রাউজার কী আটকাত তা শুধু জানায়, কিছু আটকায় না "
        "(ডিফল্ট)। ENFORCE: ব্রাউজার নিয়ম ভাঙা কিছু আটকায়। ENFORCE করার আগে কিছুদিন REPORT_ONLY "
        "চালিয়ে লগে অভিযোগ দেখুন।",
        help_en="OFF: nothing is sent. REPORT_ONLY: the browser only reports what it would block "
        "(default). ENFORCE: the browser blocks what breaks the policy. Run REPORT_ONLY "
        "for a while and read the log before you enforce.",
        choices=("OFF", "REPORT_ONLY", "ENFORCE"),
    ),
    _d(
        "SMS_SEND_BANGLA",
        "SYSTEM",
        "system",
        BOOL,
        False,
        "টেক্সট বার্তা বাংলায়",
        "Text messages in Bangla",
        help_bn="চালু করলে, যে প্রাপক বাংলা ভাষা বেছেছেন তাঁকে ঘটনার বাংলা টেক্সট (সেটিংস → বিজ্ঞপ্তি, "
        "এসএমএস চ্যানেলের বাংলা বার্তা) পাঠানো হয়; বাংলা বার্তা খালি থাকলে ইংরেজি যায়। "
        "চালুর আগে প্রদানকারীর ইউনিকোড সমর্থন যাচাই করুন; ইউনিকোড বার্তার খরচ বেশি।",
        help_en="When on, a recipient who chose Bangla gets the event's Bangla text (Settings → "
        "Notifications, the SMS channel's Bangla message); an empty Bangla message sends English. "
        "Check the provider's Unicode support first; Unicode messages cost more.",
    ),
    _d(
        "SMS_SENDER_NAME",
        "SYSTEM",
        "system",
        TEXT,
        "",
        "এসএমএস প্রেরকের নাম (মাস্ক)",
        "SMS sender name (masked)",
        help_bn="ফোনে যে নামে বার্তা দেখা যায়; প্রদানকারীর অনুমোদিত নাম হতে হবে। খালি হলে শহরের কোড ব্যবহার হয়।",
        help_en="The name shown on the phone; it must be approved by the provider. Empty: the city code is used.",  # noqa: E501
    ),
    _d(
        "EXPORT_KEPT_HOURS",
        "SYSTEM",
        "system",
        INT,
        24,
        "রিপোর্টের ফাইল রাখার সময় (ঘণ্টা)",
        "Report files kept for (hours)",
        "এই সময়ের পর তৈরি করা রিপোর্টের ফাইল আর নামানো যায় না।",
        "A report file cannot be downloaded after this time; make it again.",
        minimum=1,
        maximum=168,
    ),
    _d(
        "AUDIT_RETENTION_YEARS",
        "SYSTEM",
        "system",
        INT,
        0,
        "অডিট লগ সংরক্ষণ (বছর)",
        "Audit log retention (years)",
        "শূন্য মানে চিরকাল রাখা হবে (ইতিহাস মোছা হয় না)।",
        "0 keeps it forever (history is never deleted).",
        minimum=0,
        maximum=100,
    ),
    # ---- X13.2: the chassis chips of the manufacturers (the chassis group)
    _d(
        "CHASSIS_NUMBER_ASSIGNED_BY_DSCC",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "চেসিস নম্বর দেয় ডিএসসিসি",
        "DSCC assigns the chassis numbers",
        "চালু: চিপের সাথে ডিএসসিসি চেসিস নম্বর দেয়। বন্ধ: প্রস্তুতকারক চিপ লাগানোর সময় নম্বর দেয়।",
        "On: DSCC gives each chip its chassis number. Off: the manufacturer gives the number "
        "when it installs the chip.",
    ),
    _d(
        "CHASSIS_NUMBER_PATTERN",
        "DSCC",
        _DSCC_CHASSIS,
        TEXT,
        "{MFR}-{MODEL}-{YYYY}-{SEQ:6}",
        "চেসিস নম্বরের বিন্যাস",
        "Chassis number pattern",
        "{MFR} = প্রস্তুতকারকের কোড, {MODEL} = মডেলের নাম (ইংরেজি অক্ষর ও অঙ্ক), {YYYY} = বছর, "
        "{SEQ:n} = n অঙ্কের ক্রমিক (৩ থেকে ৯)। শুধু বড় হাতের অক্ষর, অঙ্ক, - ও /। আগের নম্বর বদলায় না।",
        "{MFR} = the manufacturer's code, {MODEL} = the model name (letters and digits), {YYYY} = "
        "the year, {SEQ:n} = a counter of n digits (3 to 9). Capital letters, digits, - and / "
        "only. Numbers already issued do not change.",
        pattern=r"(?=.*\{SEQ:[3-9]\})(?!.*\{SEQ:.*\{SEQ:)(?:[A-Z0-9/\-]|\{(?:MFR|MODEL|YYYY|SEQ:[3-9])\}){4,80}",
        required=True,
    ),
    _d(
        "CHASSIS_CHIP_REQUIRED",
        "DSCC",
        _DSCC_CHASSIS,
        BOOL,
        True,
        "চেসিস নথিতে চিপ বাধ্যতামূলক",
        "A chip is required to enter a chassis",
        "চালু থাকলে নিচের তারিখের পরে অনুমোদিত মডেলের চেসিস চিপ ছাড়া তোলা যায় না।",
        "When on, a chassis of a model approved on or after the date below cannot be entered "
        "without an installed chip.",
    ),
    _d(
        "CHASSIS_CHIP_REQUIRED_FROM",
        "DSCC",
        _DSCC_CHASSIS,
        TEXT,
        "",
        "চিপ বাধ্যতামূলক হওয়ার তারিখ (বছর-মাস-দিন)",
        "Date from which chips are required (YYYY-MM-DD)",
        "খালি থাকলে চিপ বাধ্যতামূলক নয়। ভান্ডারে চিপ আসার পর তারিখ দিন; এর আগের মডেল প্রভাবিত হয় না।",
        "Empty means chips are not yet required. Set the date once the chips are in stock; models "
        "approved before it are not affected.",
        pattern=r"(\d{4}-\d{2}-\d{2})?",
    ),
    # ---- X13.1: smart plates and chassis chips (ADR-X111)
    _d(
        "TAG_COUNTER_MAX_JUMP",
        "DSCC",
        "tags",
        INT,
        1000,
        "চিপের কাউন্টারের সর্বোচ্চ স্বাভাবিক লাফ",
        "Largest normal jump of a chip's read counter",
        "দুই যাচাইয়ের মধ্যে কাউন্টার এর চেয়ে বেশি বাড়লে যাচাই চলে, কিন্তু চিহ্ন দেওয়া হয় (বহু বার ট্যাপ হয়েছে)।",
        "When the counter rose by more between two checks the check still passes but is flagged "
        "(the chip was tapped many times).",
        minimum=1,
        maximum=1000000,
    ),
    _d(
        "TAG_TAMPER_POLICY",
        "DSCC",
        "tags",
        CHOICE,
        "FAIL",
        "টেম্পার লুপ খোলা থাকলে",
        "When the tamper loop is open",
        "FAIL: যাচাই ব্যর্থ। WARN: যাচাই চলে, চিহ্ন দেওয়া হয়।",
        "FAIL fails the check. WARN lets it pass and flags it.",
        choices=("FAIL", "WARN"),
    ),
    _d(
        "TAG_CLONE_ACTION",
        "DSCC",
        "tags",
        CHOICE,
        "BLOCK",
        "নকল বা ভুয়া চিপ ধরা পড়লে",
        "When a cloned or fake chip is detected",
        "BLOCK: চিপ আটকানো হয়। FLAG: শুধু চিহ্ন ও সতর্কতা। (ভুল সিএমএসি বা পেছনের কাউন্টারে প্রযোজ্য।)",
        "BLOCK blocks the chip. FLAG only flags it and raises the alert. (For a wrong MAC or a "
        "counter that went backwards.)",
        choices=("BLOCK", "FLAG"),
    ),
    # ---- X13.3: smart plates (ADR-X113)
    _d(
        "SMART_PLATE_FROM",
        "DSCC",
        "tags",
        TEXT,
        "",
        "স্মার্ট প্লেট চালুর তারিখ (বছর-মাস-দিন)",
        "Date from which new plates are smart (YYYY-MM-DD)",
        "খালি থাকলে স্মার্ট প্লেটের অর্ডার নিজে থেকে হয় না। তারিখের পর ইস্যু হওয়া নিবন্ধনে প্লেটের ট্যাগ বরাদ্দ হয়।",
        "Empty means no smart-plate order is made by itself. Registrations issued on or after the "
        "date get their plate tags drawn from stock.",
        pattern=r"(\d{4}-\d{2}-\d{2})?",
    ),
    _d(
        "PLATE_BIND_AT",
        "DSCC",
        "tags",
        CHOICE,
        "ISSUANCE",
        "প্লেটের ট্যাগ কখন বরাদ্দ হবে",
        "When the plate's tags are drawn",
        "ISSUANCE: নিবন্ধন ইস্যুর সময়। HANDOVER: নথি হস্তান্তর শুরুর সময়।",
        "ISSUANCE draws them when the registration is issued. HANDOVER draws them when the "
        "handover starts.",
        choices=("ISSUANCE", "HANDOVER"),
    ),
    _d(
        "BODY_TAG_REQUIRED",
        "DSCC",
        "tags",
        BOOL,
        False,
        "গাড়ির বডির স্টিকার ট্যাগ বাধ্যতামূলক",
        "A body sticker tag is required",
        "চালু থাকলে প্লেটের সঙ্গে বডির ইউএইচএফ স্টিকারও বরাদ্দ ও যুক্ত হয়।",
        "When on, a UHF body sticker is drawn and bound together with the plate.",
    ),
    _d(
        "SMART_PLATE_DEADLINE",
        "DSCC",
        "tags",
        TEXT,
        "",
        "পুরোনো প্লেট বদলের শেষ তারিখ (বছর-মাস-দিন)",
        "Deadline to replace old plates (YYYY-MM-DD)",
        "চিপহীন পুরোনো প্লেটের যান এই তারিখের পর তলবের তালিকায় ওঠে। খালি থাকলে শুধু পুরোনো প্লেট দেখায়।",
        "Vehicles with an old (chipless) plate are listed as due after this date. Empty lists the "
        "old plates without a due date.",
        pattern=r"(\d{4}-\d{2}-\d{2})?",
    ),
    _d(
        "TAG_ALERT_ROLES",
        "DSCC",
        "tags",
        JSON,
        ["cro", "police_admin"],
        "চিপ সতর্কতা পাবেন যে রোলগুলো",
        "Roles that receive tag alerts",
        "প্রতি লাইনে একটি রোল কোড।",
        "One role code per line.",
        item="text",
    ),
    _d(
        "READ_RULE_TAG",
        "POLICE",
        "enforcement",
        BOOL,
        True,
        "রিডে অচেনা, আটকানো বা ভুয়া ট্যাগ ধরা",
        "Reads: flag an unknown, blocked or fake tag",
        "চালু থাকলে রিডারে ধরা অচেনা, আটকানো বা প্রমাণে ব্যর্থ ট্যাগ নজরদারির তালিকায় ওঠে।",
        "On: a tag a reader sees that is unknown, blocked or failed its proof goes on the watch list.",  # noqa: E501
    ),
    _d(
        "READ_RULE_REGISTRATION",
        "POLICE",
        "enforcement",
        BOOL,
        True,
        "রিডে স্থগিত, বাতিল বা মেয়াদোত্তীর্ণ নিবন্ধন ধরা",
        "Reads: flag a suspended, cancelled or expired registration",
        "চালু থাকলে এমন নিবন্ধনের গাড়ি নজরদারির তালিকায় ওঠে।",
        "On: a vehicle with such a registration goes on the watch list.",
    ),
    _d(
        "READ_RULE_FITNESS",
        "POLICE",
        "enforcement",
        BOOL,
        True,
        "রিডে ফিটনেস মেয়াদোত্তীর্ণ গাড়ি ধরা",
        "Reads: flag an expired fitness certificate",
        "চালু থাকলে বৈধ ফিটনেস সনদ নেই এমন গাড়ি নজরদারির তালিকায় ওঠে।",
        "On: a vehicle with no valid fitness certificate goes on the watch list.",
    ),
    _d(
        "READ_RULE_FINES",
        "POLICE",
        "enforcement",
        BOOL,
        True,
        "রিডে অপরিশোধিত জরিমানা ধরা",
        "Reads: flag unpaid fines",
        "চালু থাকলে নির্ধারিত অঙ্কের বেশি অপরিশোধিত জরিমানার গাড়ি নজরদারির তালিকায় ওঠে।",
        "On: a vehicle owing more than the alert amount goes on the watch list.",
    ),
    _d(
        "READ_RULE_MOVED_PLATE",
        "POLICE",
        "enforcement",
        BOOL,
        True,
        "রিডে সরানো প্লেট ধরা",
        "Reads: flag a moved plate",
        "চালু থাকলে হ্যান্ডহেল্ডে প্লেটের ট্যাগ বডির ট্যাগ ছাড়া বা অন্য গাড়ির বডির ট্যাগসহ পড়লে নজরদারির তালিকায় ওঠে।",
        "On: a plate tag a handheld reads without its body tag, or with another vehicle's, goes on the watch list.",  # noqa: E501
    ),
    _d(
        "READ_RULE_CLONE",
        "POLICE",
        "enforcement",
        BOOL,
        True,
        "রিডে দূরত্ব দেখে নকল ট্যাগ ধরা",
        "Reads: flag a tag cloned by distance",
        "চালু থাকলে একই ট্যাগ অল্প সময়ে দূরের দুই জায়গায় দেখা গেলে নজরদারির তালিকায় ওঠে।",
        "On: the same tag seen in two places too far apart for the time between goes on the watch list.",  # noqa: E501
    ),
    _d(
        "READ_PAIR_NEEDS_PROOF",
        "POLICE",
        "enforcement",
        BOOL,
        True,
        "প্লেট ও বডির জোড়ায় প্রমাণ লাগবে",
        "Plate and body pair needs proof",
        "চালু থাকলে বডির ট্যাগ প্রমাণসহ (TAM1) পড়া না হলে জোড়া মেলেনি ধরা হয়; প্রমাণহীন পাঠ কিছু মেলায় না।",
        "On: a body tag read without proof (TAM1) does not complete the pair. A read without proof never clears anything.",  # noqa: E501
    ),
    _d(
        "ENF_READ_ALERT_MIN_DUE",
        "POLICE",
        "enforcement",
        DECIMAL,
        "500",
        "রিডে জরিমানার সতর্কতার ন্যূনতম বকেয়া (টাকা)",
        "Fine alert: least amount owing (BDT)",
        "এই অঙ্ক বা তার বেশি জরিমানা বকেয়া থাকা গাড়ি রিডারে ধরা পড়লে নজরদারির তালিকায় ওঠে।",
        "A vehicle a reader sees that owes this much or more in fines goes on the watch list.",
        minimum=0,
    ),
    _d(
        "READER_MAX_AGE_SECONDS",
        "POLICE",
        "enforcement",
        INT,
        60,
        "রিডারের অনুরোধের সর্বোচ্চ বয়স (সেকেন্ড)",
        "Oldest reader request accepted (seconds)",
        "এর চেয়ে পুরোনো বা এর চেয়ে বেশি আগাম সময়ের স্বাক্ষরিত অনুরোধ প্রত্যাখ্যাত হয়।",
        "A signed request older, or dated further ahead, is refused.",
        minimum=10,
        maximum=600,
    ),
    _d(
        "READER_MAX_BATCH",
        "POLICE",
        "enforcement",
        INT,
        200,
        "এক অনুরোধে সর্বোচ্চ রিড",
        "Most reads in one request",
        "এর বেশি রিডের অনুরোধ প্রত্যাখ্যাত হয়।",
        "A request with more reads is refused.",
        minimum=1,
        maximum=2000,
    ),
    _d(
        "WATCH_SMS_RULES",
        "POLICE",
        "enforcement",
        JSON,
        [],
        "যে নজরদারি কারণে ডিউটি অফিসারকে এসএমএস যাবে",
        "Watch reasons that also text the duty officers",
        "প্রতি লাইনে একটি কারণের কোড (যেমন TAG_FAKE, CLONE_DISTANCE)। ফাঁকা থাকলে কোনো এসএমএস যায় না; অ্যাপে ও ইমেইলে সবসময় জানানো হয়।",  # noqa: E501
        "One reason code per line (for example TAG_FAKE, CLONE_DISTANCE). Empty means no SMS; "
        "the in-app message and the email are always sent.",
        item="text",
    ),
    _d(
        "WATCH_DUTY_ROLES",
        "POLICE",
        "enforcement",
        JSON,
        ["police_inspector"],
        "নজরদারির এসএমএস পাবেন যে রোলগুলো",
        "Roles that receive the watch SMS (duty officers)",
        "প্রতি লাইনে একটি রোল কোড; শুধু ঘটনার এলাকার (বিভাগ বা অঞ্চল) অফিসাররা পান।",
        "One role code per line; only the officers whose area covers the event are texted.",
        item="text",
    ),
    _d(
        "READER_RATE_PER_MINUTE",
        "POLICE",
        "enforcement",
        INT,
        60,
        "রিডার প্রতি মিনিটে সর্বোচ্চ অনুরোধ",
        "Most requests a reader may send a minute",
        "সীমা পেরোলে অনুরোধ প্রত্যাখ্যাত হয় (রিডার আবার পাঠাবে)।",
        "Over the limit a request is refused (the reader sends it again).",
        minimum=1,
        maximum=6000,
    ),
    _d(
        "READ_DEBOUNCE_SECONDS",
        "POLICE",
        "enforcement",
        INT,
        10,
        "একই ট্যাগের পুনরাবৃত্ত পাঠ উপেক্ষার সময় (সেকেন্ড)",
        "Ignore the same tag again at one reader for (seconds)",
        "একই রিডারে এই সময়ের মধ্যে একই ট্যাগের আবার পাঠ গোনা হয় না।",
        "The same tag read again at the same reader inside this time is counted as a repeat only.",
        minimum=0,
        maximum=3600,
    ),
    _d(
        "READ_PAIR_WINDOW_SECONDS",
        "POLICE",
        "enforcement",
        INT,
        15,
        "প্লেট ও বডির ট্যাগ জোড়ার সময়সীমা (সেকেন্ড)",
        "Plate and body tag pairing window (seconds)",
        "হ্যান্ডহেল্ডে এই সময়ের মধ্যে পড়া প্লেট ও বডির ট্যাগ একই গাড়ির কিনা মেলানো হয়।",
        "Plate and body tags a handheld reads inside this time are checked against each other.",
        minimum=1,
        maximum=300,
    ),
    _d(
        "READ_CLONE_MAX_SPEED_KMH",
        "POLICE",
        "enforcement",
        INT,
        80,
        "নকল ধরার সর্বোচ্চ বিশ্বাসযোগ্য গতি (কিমি/ঘণ্টা)",
        "Fastest believable speed for clone detection (km/h)",
        "দুই পাঠের দূরত্ব ও সময় থেকে এর বেশি গতি হলে ট্যাগ নকল সন্দেহ করা হয়।",
        "If two reads imply a faster trip than this, the tag is suspected cloned.",
        minimum=10,
        maximum=500,
    ),
    _d(
        "READ_CLONE_MIN_KM",
        "POLICE",
        "enforcement",
        DECIMAL,
        "0.5",
        "নকল ধরার ন্যূনতম দূরত্ব (কিমি)",
        "Least distance for clone detection (km)",
        "এর কাছাকাছি দুই রিডারের পাঠ নকল ধরা হয় না (জিপিএসের ভুল এড়াতে)।",
        "Reads closer than this are never a clone (it hides GPS jitter).",
        minimum=0,
    ),
    _d(
        "WATCH_DEDUPE_MINUTES",
        "POLICE",
        "enforcement",
        INT,
        60,
        "একই কারণের নজরদারি ঘটনা একত্র করার সময় (মিনিট)",
        "Merge repeats of the same watch event for (minutes)",
        "একই গাড়ি বা ট্যাগে একই কারণ এই সময়ের মধ্যে আবার ঘটলে নতুন ঘটনা হয় না, গণনা বাড়ে।",
        "The same reason on the same vehicle or tag inside this time adds to one event.",
        minimum=1,
        maximum=10080,
    ),
    _d(
        "READ_EPC_PREFIX",
        "POLICE",
        "enforcement",
        TEXT,
        "3034",
        "আমাদের ট্যাগের ইপিসি-র শুরু",
        "How our tags' EPC begins (hex)",
        "এই দিয়ে শুরু হওয়া অথচ নিবন্ধনে নেই এমন ট্যাগ 'অচেনা' ধরা হয়; অন্য ট্যাগ (দোকানের পণ্য ইত্যাদি) উপেক্ষিত। খালি থাকলে সব অচেনা ট্যাগ ধরা হয়।",  # noqa: E501
        "A tag that begins this way and is not in the registry is flagged as unknown; any other tag (shop goods and so on) is ignored. Empty flags every unknown tag.",  # noqa: E501
        pattern=r"[0-9A-Fa-f]{0,8}",
    ),
]

# Structured settings that have their own page; they are versioned too (codes as stored). Each
# row: (code, group, permission, editor page, English label, Bangla label).
_MANAGED_ROWS: tuple[tuple[str, str, str, str, str, str], ...] = (
    (
        "FORMAT",
        "number_format",
        "settings.number_format_manage",
        "/settings/number-format",
        "Registration number format",
        "নিবন্ধন নম্বরের বিন্যাস",
    ),
    (
        "REG_NUMBER_LABEL_BN",
        "number_format",
        "settings.number_format_manage",
        "/settings/number-format",
        "Number label on the card",
        "কার্ডে নম্বরের লেবেল",
    ),
    (
        "PLATE_LAYOUT",
        "plate",
        "settings.plate_manage",
        "/settings/plate",
        "Plate layout",
        "প্লেটের নকশা",
    ),
    ("CARD_LAYOUT", "card", "settings.card_manage", "/settings/card", "Card layout", "কার্ডের নকশা"),
    (
        "CARD_RULES_BN",
        "card",
        "settings.card_manage",
        "/settings/card",
        "Card back rules",
        "কার্ডের পেছনের নিয়ম",
    ),
    (
        "PLATE_SIGNATORY_USER",
        "signatory",
        "settings.signatory_manage",
        "/settings/signatory",
        "Plate signatory",
        "প্লেটের স্বাক্ষরকারী",
    ),
    (
        "CARD_SIGNATORY_USER",
        "signatory",
        "settings.signatory_manage",
        "/settings/signatory",
        "Card signatory",
        "কার্ডের স্বাক্ষরকারী",
    ),
    (
        "MUSHAK_SIGNATORY_USER",
        "signatory",
        "settings.signatory_manage",
        "/settings/signatory",
        "Mushak signatory",
        "মূসক স্বাক্ষরকারী",
    ),
    (
        "LICENCE_SIGNATORY_USER",
        "signatory",
        "settings.signatory_manage",
        "/settings/signatory",
        "Licence signatory",
        "লাইসেন্সের স্বাক্ষরকারী",
    ),
    (
        "SIGNATORY_TITLE_BN",
        "signatory",
        "settings.signatory_manage",
        "/settings/signatory",
        "Signatory title (Bangla)",
        "স্বাক্ষরকারীর পদবি (বাংলা)",
    ),
    (
        "SIGNATORY_TITLE_EN",
        "signatory",
        "settings.signatory_manage",
        "/settings/signatory",
        "Signatory title (English)",
        "স্বাক্ষরকারীর পদবি (ইংরেজি)",
    ),
    (
        "SIGNATORY_OFFICE_BN",
        "signatory",
        "settings.signatory_manage",
        "/settings/signatory",
        "Signatory office (Bangla)",
        "স্বাক্ষরকারীর কার্যালয় (বাংলা)",
    ),
    (
        "SIGNATORY_OFFICE_EN",
        "signatory",
        "settings.signatory_manage",
        "/settings/signatory",
        "Signatory office (English)",
        "স্বাক্ষরকারীর কার্যালয় (ইংরেজি)",
    ),
    ("DSCC_BIN", "mushak", "finance.tax_manage", "/settings/tax", "DSCC BIN", "ডিএসসিসির বিআইএন"),
    (
        "MUSHAK_SUPPLIER_NAME_BN",
        "mushak",
        "finance.tax_manage",
        "/settings/tax",
        "Supplier name (Bangla)",
        "সরবরাহকারীর নাম (বাংলা)",
    ),
    (
        "MUSHAK_SUPPLIER_NAME_EN",
        "mushak",
        "finance.tax_manage",
        "/settings/tax",
        "Supplier name (English)",
        "সরবরাহকারীর নাম (ইংরেজি)",
    ),
    (
        "MUSHAK_SUPPLIER_ADDRESS_BN",
        "mushak",
        "finance.tax_manage",
        "/settings/tax",
        "Supplier address (Bangla)",
        "সরবরাহকারীর ঠিকানা (বাংলা)",
    ),
    (
        "MUSHAK_SUPPLIER_ADDRESS_EN",
        "mushak",
        "finance.tax_manage",
        "/settings/tax",
        "Supplier address (English)",
        "সরবরাহকারীর ঠিকানা (ইংরেজি)",
    ),
    (
        "CHASSIS_FIELDS_EDITABLE",
        "fleet",
        "settings.fleet_masters_manage",
        "/settings/chassis",
        "Fields filled from the chassis list are editable",
        "চেসিস তালিকা থেকে নেওয়া ঘর সম্পাদনযোগ্য",
    ),
)
_MANAGED: list[SettingDef] = [
    SettingDef(code, "DSCC", group, JSON, {}, bn, en, permission=perm, managed=True, editor=editor)
    for code, group, perm, editor, en, bn in _MANAGED_ROWS
]

REGISTRY: dict[str, SettingDef] = {d.key: d for d in (*_DEFS, *_MANAGED)}
if len(REGISTRY) != len(_DEFS) + len(_MANAGED):  # a duplicate key must fail at import
    raise ValueError("duplicate setting key in the registry")
for _d_ in REGISTRY.values():
    if (_d_.owner, _d_.group) not in GROUP_MODULES:
        raise ValueError(f"setting {_d_.key}: its group has no module (GROUP_MODULES)")
    if _d_.type not in TYPES or _d_.owner not in OWNERS:
        raise ValueError(f"setting {_d_.key}: bad type or owner")
    if _d_.type == CHOICE and _d_.default not in _d_.choices:
        raise ValueError(f"setting {_d_.key}: the default is not one of the choices")

# the permission codes the registry needs (settings.dscc.<group>, settings.police.<group>, system)
SETTINGS_PERMISSIONS: frozenset[str] = frozenset(
    d.permission
    for d in REGISTRY.values()
    if d.permission.startswith("settings.") and not d.managed
)


def module_of_permission(code: str) -> str:
    """The module of a settings permission (the group it changes)."""
    return next(d.module for d in REGISTRY.values() if d.permission == code)


def get_def(key: str) -> SettingDef | None:
    return REGISTRY.get(key)


def defs_for(owner: str | None = None) -> list[SettingDef]:
    return [d for d in REGISTRY.values() if owner is None or d.owner == owner]


def _bad(key: str, why: str) -> BusinessRuleError:
    return BusinessRuleError.from_code("SETTING_INVALID", key=key, why=why)


def validate_value(definition: SettingDef, value: Any) -> Any:
    """The value in its stored form, or ``SETTING_INVALID``. Managed settings are structured and
    validated by their own services."""
    key, t = definition.key, definition.type
    if definition.managed:
        return value
    lo, hi = definition.minimum, definition.maximum
    if t == BOOL:
        if not isinstance(value, bool):
            raise _bad(key, "true or false")
        return value
    if t == INT:
        if isinstance(value, bool) or not isinstance(value, int):
            raise _bad(key, "a whole number")
        if (lo is not None and value < lo) or (hi is not None and value > hi):
            raise _bad(key, f"between {lo} and {hi}")
        return value
    if t == DECIMAL:
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            raise _bad(key, "a number") from None
        if (
            not number.is_finite()
            or (lo is not None and number < lo)
            or (hi is not None and number > hi)
        ):
            raise _bad(key, f"a number between {lo} and {hi}" if lo is not None else "a number")
        return str(number)
    if t == TEXT:
        if not isinstance(value, str):
            raise _bad(key, "text")
        text = value.strip()
        if definition.required and not text:
            raise _bad(key, "text that is not empty")
        if text and definition.pattern and not re.fullmatch(definition.pattern, text):
            raise _bad(key, "text in the allowed form")
        return text
    if t == CHOICE:
        if value not in definition.choices:
            raise _bad(key, "one of " + ", ".join(definition.choices))
        return value
    # JSON: a list of ints or of texts (the only structured values the generic form edits)
    if not isinstance(value, list):
        raise _bad(key, "a list")
    if definition.item == "int":
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in value):
            raise _bad(key, "whole numbers")
        if any((lo is not None and v < lo) or (hi is not None and v > hi) for v in value):
            raise _bad(key, f"between {lo} and {hi}")
        return sorted(set(value), reverse=True)
    if not all(isinstance(v, str) and v.strip() for v in value):
        raise _bad(key, "texts")
    texts = [v.strip() for v in value]
    if definition.choices and not set(texts) <= set(definition.choices):
        raise _bad(key, "only " + ", ".join(definition.choices))
    return texts
