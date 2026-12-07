"""The mock NID portal's own pages (X2.6, new look in X10.2): sign-in, dashboard, search and a
record view in Bangla or English, for staff accounts of this portal only. A NID is searched with a
POST form, so it never lands in a URL; a record is opened by its row id."""

import hashlib
import hmac
import re

from django.conf import settings
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.views import LoginView
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from hub.models import City, Count

from .matching import normalise_nid
from .models import NidRecord

LANGS = ("bn", "en")
MAX_RESULTS = 50

TEXT = {
    "bn": {
        "title": "জাতীয় পরিচয়পত্র যাচাই (মহড়া)",
        "subtitle": "নির্বাচন কমিশনের সেবার নকল · শুধু বানানো তথ্য",
        "search": "খুঁজুন",
        "search_label": "এনআইডি নম্বর বা নাম",
        "search_hint": "পুরো বা আংশিক এনআইডি নম্বর (১০, ১৩ বা ১৭ অঙ্ক), অথবা বাংলা বা ইংরেজি নাম।",
        "results": "ফলাফল",
        "recent": "সাম্প্রতিক রেকর্ড",
        "none": "কোনো রেকর্ড পাওয়া যায়নি।",
        "total": "মোট রেকর্ড",
        "nid": "এনআইডি নম্বর",
        "name": "নাম",
        "name_bn": "নাম (বাংলা)",
        "name_en": "নাম (ইংরেজি)",
        "father": "পিতার নাম",
        "mother": "মাতার নাম",
        "dob": "জন্ম তারিখ",
        "gender": "লিঙ্গ",
        "present": "বর্তমান ঠিকানা",
        "permanent": "স্থায়ী ঠিকানা",
        "status": "অবস্থা",
        "photo": "ছবি নেই (মহড়া)",
        "back": "← অনুসন্ধানে ফিরুন",
        "admin": "প্রশাসন",
        "logout": "লগ আউট",
        "lang": "English",
        "MALE": "পুরুষ",
        "FEMALE": "নারী",
        "OTHER": "অন্যান্য",
        "ACTIVE": "সক্রিয়",
        "BLOCKED": "অবরুদ্ধ",
        "open": "দেখুন",
        "showing": "দেখানো হচ্ছে",
        "mock": "মক / Mock — ডেমো ব্যবহারের জন্য",
        "login": "প্রবেশ করুন",
        "username": "ব্যবহারকারীর নাম",
        "password": "পাসওয়ার্ড",
        "login_error": "নাম বা পাসওয়ার্ড ঠিক নেই, অথবা এই অ্যাকাউন্টের অনুমতি নেই।",
        "overview": "এক নজরে",
        "active_count": "সক্রিয়",
        "blocked_count": "অবরুদ্ধ",
        "cities": "হাবের সিটি কর্পোরেশন",
        "reported": "হাবে জানানো এনআইডি",
        "hub_admin": "হাব: সিটি ও মোট হিসাব",
        "hub_cities": "সিটি কর্পোরেশন",
        "hub_totals": "মোট হিসাব",
        "history": "হাবে যাচাইয়ের ইতিহাস",
        "history_hint": "কোন সিটি কর্পোরেশন এই এনআইডিতে কী কতটি আছে বলে সর্বশেষ জানিয়েছে।",
        "history_none": "হাবে এই এনআইডির কোনো তথ্য নেই।",
        "city": "সিটি কর্পোরেশন",
        "kind": "ধরন",
        "count": "সংখ্যা",
        "reported_at": "সর্বশেষ জানানো",
        "ERICKSHAW": "ই-রিকশা",
        "DRIVING": "চালক লাইসেন্স",
        "GARAGE": "গ্যারেজ",
        "CHARGING": "চার্জিং স্টেশন",
        "MANUFACTURER": "প্রস্তুতকারক",
    },
    "en": {
        "title": "National ID check (mock)",
        "subtitle": "A stand-in for the Election Commission service · invented data only",
        "search": "Search",
        "search_label": "NID number or name",
        "search_hint": "A whole or partial NID (10, 13 or 17 digits), or a Bangla or English name.",
        "results": "Results",
        "recent": "Recent records",
        "none": "No record found.",
        "total": "Records",
        "nid": "NID number",
        "name": "Name",
        "name_bn": "Name (Bangla)",
        "name_en": "Name (English)",
        "father": "Father's name",
        "mother": "Mother's name",
        "dob": "Date of birth",
        "gender": "Gender",
        "present": "Present address",
        "permanent": "Permanent address",
        "status": "Status",
        "photo": "No photo (mock)",
        "back": "← Back to search",
        "admin": "Administration",
        "logout": "Log out",
        "lang": "বাংলা",
        "MALE": "Male",
        "FEMALE": "Female",
        "OTHER": "Other",
        "ACTIVE": "Active",
        "BLOCKED": "Blocked",
        "open": "Open",
        "showing": "Showing",
        "mock": "মক / Mock — ডেমো ব্যবহারের জন্য",
        "login": "Sign in",
        "username": "Username",
        "password": "Password",
        "login_error": "Wrong name or password, or this account has no access.",
        "overview": "At a glance",
        "active_count": "Active",
        "blocked_count": "Blocked",
        "cities": "Cities on the hub",
        "reported": "NIDs reported to the hub",
        "hub_admin": "Hub: cities and totals",
        "hub_cities": "Cities",
        "hub_totals": "Totals",
        "history": "Verification history at the hub",
        "history_hint": "What each city corporation last reported that it holds for this NID.",
        "history_none": "The hub has nothing for this NID.",
        "city": "City",
        "kind": "Kind",
        "count": "Count",
        "reported_at": "Last reported",
        "ERICKSHAW": "E-rickshaw",
        "DRIVING": "Driving licence",
        "GARAGE": "Garage",
        "CHARGING": "Charging station",
        "MANUFACTURER": "Manufacturer",
    },
}
_BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_ASCII_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def _lang(request) -> str:
    asked = request.GET.get("lang")
    if asked in LANGS:
        request.session["nidmock_lang"] = asked
    lang = request.session.get("nidmock_lang", "bn")
    return lang if lang in LANGS else "bn"


def _digits(text: str, lang: str) -> str:
    return text.translate(_BN_DIGITS) if lang == "bn" else text


def _row(record: NidRecord, lang: str) -> dict:
    t = TEXT[lang]
    return {
        "id": record.pk,
        "nid": _digits(record.nid, lang),
        "name": (record.name_bn if lang == "bn" else record.name_en) or record.name_bn,
        "other_name": record.name_en if lang == "bn" else record.name_bn,
        "dob": _digits(record.date_of_birth.strftime("%d-%m-%Y"), lang),
        "gender": t.get(record.gender, record.gender),
        "status": record.status,
        "status_label": t.get(record.status, record.status),
    }


def search(query: str):
    """Records matching a NID (whole or part, at least 4 digits, Bangla digits allowed) or every
    word of a name in Bangla or English."""
    query = (query or "").strip()
    if not query:
        return NidRecord.objects.none()
    compact = re.sub(r"[\s-]", "", query.translate(_ASCII_DIGITS))
    if compact.isdigit():
        if len(compact) < 4:
            return NidRecord.objects.none()
        return NidRecord.objects.filter(nid__contains=normalise_nid(compact))
    q = Q()
    for word in query.split():
        q &= Q(name_bn__icontains=word) | Q(name_en__icontains=word)
    return NidRecord.objects.filter(q)


def _page(request) -> dict:
    """What every page of the portal needs."""
    lang = _lang(request)
    return {"t": TEXT[lang], "lang": lang, "other_lang": "en" if lang == "bn" else "bn"}


class PortalLogin(LoginView):
    """The portal's own sign-in page. Only staff accounts, as in the admin."""

    template_name = "records/login.html"
    authentication_form = AdminAuthenticationForm

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), **_page(self.request)}


def dashboard(lang: str) -> list[dict]:
    t = TEXT[lang]
    numbers = [
        ("total", NidRecord.objects.count()),
        ("active_count", NidRecord.objects.filter(status=NidRecord.Status.ACTIVE).count()),
        ("blocked_count", NidRecord.objects.filter(status=NidRecord.Status.BLOCKED).count()),
        ("cities", City.objects.filter(is_active=True).count()),
        ("reported", Count.objects.filter(count__gt=0).values("nid_hash").distinct().count()),
    ]
    return [{"key": key, "label": t[key], "value": _digits(str(n), lang)} for key, n in numbers]


def hub_history(nid: str, lang: str) -> list[dict]:
    """The hub's latest report per city and kind for one NID. The hub keeps hashes only, so the
    hash is computed here the way every city computes it; without the pepper there is nothing."""
    pepper = settings.NATIONAL_NID_PEPPER
    if not pepper:
        return []
    digest = hmac.new(pepper.encode(), nid.encode(), hashlib.sha256).hexdigest()
    t = TEXT[lang]
    rows = Count.objects.filter(nid_hash=digest, count__gt=0).select_related("city")
    return [
        {
            "city": row.city.name_bn if lang == "bn" else row.city.name_en,
            "kind": t.get(row.kind, row.kind),
            "count": _digits(str(row.count), lang),
            "at": _digits(timezone.localtime(row.updated_at).strftime("%d-%m-%Y %H:%M"), lang),
        }
        for row in rows.order_by("city__code", "kind")
    ]


@staff_member_required(login_url="login")
@require_http_methods(["GET", "POST"])
def home(request):
    lang = _lang(request)
    query = request.POST.get("q", "") if request.method == "POST" else ""
    if query:
        found = search(query)
        rows, heading = found[:MAX_RESULTS], TEXT[lang]["results"]
        count = found.count()
    else:
        rows, heading = NidRecord.objects.order_by("-updated_at", "nid")[:20], TEXT[lang]["recent"]
        count = None
    return render(
        request,
        "records/portal_search.html",
        {
            **_page(request),
            "stats": dashboard(lang),
            "query": query,
            "rows": [_row(r, lang) for r in rows],
            "heading": heading,
            "count": _digits(str(count), lang) if count is not None else None,
        },
    )


@staff_member_required(login_url="login")
def record(request, pk: int):
    lang = _lang(request)
    rec = get_object_or_404(NidRecord, pk=pk)
    father = rec.father_name_bn if lang == "bn" else rec.father_name_en
    mother = rec.mother_name_bn if lang == "bn" else rec.mother_name_en
    return render(
        request,
        "records/portal_record.html",
        {
            **_page(request),
            "history": hub_history(rec.nid, lang),
            "r": _row(rec, lang),
            "rec": rec,
            "father": father or rec.father_name_bn or rec.father_name_en,
            "mother": mother or rec.mother_name_bn or rec.mother_name_en,
        },
    )


urlpatterns = [
    path("", home, name="portal-home"),
    path("record/<int:pk>/", record, name="portal-record"),
]
