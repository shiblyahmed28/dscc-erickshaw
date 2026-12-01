"""Who may open a garage photo (X1.2, G4-3): staff with the garage list permission, for garages
in their area. The uploader may always (core/files.py). The garage owner follows in X7."""

from typing import Any

from apps.iam.scoping import scope_queryset

from .models import Garage

_PERMISSIONS = ("page.garages", "garage.manage")
_SCOPE = {"OP_ZONE": "ward__op_zone_id", "WARD": "ward_id"}


def may_read_garage_photo(user: Any, file: Any) -> bool:
    if getattr(user, "user_type", "") != "STAFF":
        return False
    garages = Garage.objects.filter(photo_file=file)
    return any(
        scope_queryset(garages, user, code, scope_paths=_SCOPE).exists() for code in _PERMISSIONS
    )
