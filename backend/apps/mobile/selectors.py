"""What the mobile app asks about the signed-in user."""

from typing import Any

from apps.iam.models import User
from apps.iam.permissions import user_has_permission
from apps.iam.serializers import MeSerializer

# The app shows a button when the flag is true; the API behind the button checks again.
FLAG_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "can_scan": ("profile.view_via_qr",),  # what ``/mobile/scan/`` checks (ADR-M22)
    "can_file_case": ("violation.record",),
    "can_search": ("page.owners", "page.drivers", "page.vehicles", "page.applications"),
    "can_view_tasks": ("page.approvals",),
}


def flags(user: User) -> dict[str, bool]:
    """From the real permission codes; citizens get none (``user_has_permission`` is staff only)."""
    return {
        name: any(user_has_permission(user, code) for code in codes)
        for name, codes in FLAG_PERMISSIONS.items()
    }


def me(user: User) -> dict[str, Any]:
    web = MeSerializer(user)
    org = web.get_organisation(user)
    return {
        "user_type": user.user_type,
        "id": str(user.pk),
        "name_bn": user.full_name_bn,
        "name_en": user.full_name_en,
        "designation_bn": user.designation_bn,
        "designation_en": user.designation_en,
        "organisation": (
            {"kind": org["kind"], "name_bn": org["name_bn"], "name_en": org["name_en"]}
            if org
            else None
        ),
        "roles": web.get_roles(user),
        "flags": flags(user),
    }
