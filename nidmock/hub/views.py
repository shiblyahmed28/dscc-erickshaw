"""``POST /api/v1/hub/report/`` and ``/api/v1/hub/totals/`` with the city's ``X-API-Key`` (X2.6).

Only ``city``, ``nid_hash``, ``kind`` and ``count`` are accepted: any other field (a name, a NID)
is refused, so a city cannot send more than the hub needs. The hash is never logged."""

import json
import re

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from records.views import _limited

from .models import HASH_RE, KINDS, City, Count, key_digest

MAX_COUNT = 1000
REPORT_FIELDS = {"city", "nid_hash", "kind", "count"}
TOTALS_FIELDS = {"nid_hash"}


def _caller(request) -> City | None:
    given = request.headers.get("X-API-Key", "")
    if not given:
        return None
    return City.objects.filter(api_key_hash=key_digest(given), is_active=True).first()


def _body(request) -> dict | None:
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def _bad(detail: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"detail": detail}, status=status)


def _guard(request):
    city = _caller(request)
    if city is None:
        return None, _bad("A valid X-API-Key is required.", 401)
    if _limited(f"hub:{city.code}", settings.HUB_RATE_LIMIT_PER_MINUTE):
        return None, _bad("Too many requests.", 429)
    return city, None


@csrf_exempt
@require_POST
def report(request):
    city, refused = _guard(request)
    if refused:
        return refused
    body = _body(request)
    if body is None:
        return _bad("The body must be a JSON object.")
    if set(body) != REPORT_FIELDS:
        return _bad("Send exactly city, nid_hash, kind and count.")
    if body["city"] != city.code:
        return _bad("This key belongs to another city.", 403)
    nid_hash, kind, count = body["nid_hash"], body["kind"], body["count"]
    if not isinstance(nid_hash, str) or not re.match(HASH_RE, nid_hash):
        return _bad("nid_hash must be 64 lower-case hex characters.")
    if kind not in KINDS:
        return _bad("Unknown kind.")
    if not isinstance(count, int) or isinstance(count, bool) or not 0 <= count <= MAX_COUNT:
        return _bad("count must be a whole number from 0.")
    Count.objects.update_or_create(
        city=city, nid_hash=nid_hash, kind=kind, defaults={"count": count}
    )
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def totals(request):
    city, refused = _guard(request)
    if refused:
        return refused
    body = _body(request)
    if body is None or set(body) != TOTALS_FIELDS:
        return _bad("Send exactly nid_hash.")
    nid_hash = body["nid_hash"]
    if not isinstance(nid_hash, str) or not re.match(HASH_RE, nid_hash):
        return _bad("nid_hash must be 64 lower-case hex characters.")
    out: dict[str, dict[str, int]] = {}
    rows = Count.objects.filter(nid_hash=nid_hash, count__gt=0, city__is_active=True)
    for row in rows.select_related("city"):
        out.setdefault(row.kind, {})[row.city.code] = row.count
    return JsonResponse({"city": city.code, "totals": out})
