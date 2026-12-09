"""``GET /mobile/files/<id>/`` (M1.3): a photo's bytes for the app, which sends its sign-in with
every request and need not reach the file store itself. The web's rule decides
(``core.files.can_access``); anything but a picture, and anything refused, is the same 404."""

from django.http import Http404, HttpResponse

from apps.core import files, storage
from apps.core.models import File

MAX_BYTES = 10 * 1024 * 1024


def photo(user: object, pk: str) -> HttpResponse:
    record = File.objects.filter(pk=pk).first()
    if (
        record is None
        or not record.mime_type.startswith("image/")
        or not files.can_access(user, record)
    ):
        raise Http404
    response = HttpResponse(
        storage.read_object(record.object_key, max_bytes=MAX_BYTES),
        content_type=record.mime_type,
    )
    response["Cache-Control"] = "private, no-store"
    return response
