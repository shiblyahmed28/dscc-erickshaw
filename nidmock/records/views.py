"""``POST /api/v1/verify/`` with ``X-API-Key`` (the main system calls it inside the
Docker network)."""

import hmac
import json

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import matching
from .models import NidRecord


def _limited(key: str, per_minute: int | None = None) -> bool:
    """A fixed one-minute window per API key and caller; the NID itself is never part of a key."""
    bucket = f"nidmock:rate:{key}:{timezone.now():%Y%m%d%H%M}"
    cache.add(bucket, 0, 70)
    return cache.incr(bucket) > (per_minute or settings.RATE_LIMIT_PER_MINUTE)


@csrf_exempt
@require_POST
def verify(request):
    given = request.headers.get("X-API-Key", "")
    if not given or not hmac.compare_digest(given.encode(), settings.API_KEY.encode()):
        return JsonResponse({"detail": "A valid X-API-Key is required."}, status=401)
    # nothing proxies this service (X10.2): a forwarded-for header would be the caller's own claim
    if _limited(request.META.get("REMOTE_ADDR", "")):
        return JsonResponse({"detail": "Too many requests."}, status=429)
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"detail": "The body must be JSON."}, status=400)
    if not isinstance(body, dict):
        return JsonResponse({"detail": "The body must be a JSON object."}, status=400)
    nid = matching.normalise_nid(body.get("nid"))
    if not nid:
        return JsonResponse({"detail": "nid is required."}, status=400)
    record = NidRecord.objects.filter(nid=nid).first()
    out = matching.verify(record, body)
    out["checked_at"] = timezone.now().isoformat()
    return JsonResponse(out)
