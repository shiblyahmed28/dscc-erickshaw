"""The mock NID portal's own pages (X2.6): search and a record view in Bangla or English, behind
the unchanged admin login. A NID is searched with a POST form, so it never lands in a URL; a
record is opened by its row id."""

import re

from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.urls import path
from django.views.decorators.http import require_http_methods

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
            "t": TEXT[lang],
            "lang": lang,
            "other_lang": "en" if lang == "bn" else "bn",
            "query": query,
            "rows": [_row(r, lang) for r in rows],
            "heading": heading,
            "count": _digits(str(count), lang) if count is not None else None,
            "total": _digits(str(NidRecord.objects.count()), lang),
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
            "t": TEXT[lang],
            "lang": lang,
            "other_lang": "en" if lang == "bn" else "bn",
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
