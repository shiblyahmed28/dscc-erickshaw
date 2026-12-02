"""Licensing admin (X3.1): read only. Licences change through the services (events, audit)."""

from typing import Any

from django.contrib import admin

from .models import Licence, LicenceEvent


class _ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request: Any) -> bool:
        return False

    def has_change_permission(self, request: Any, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: Any, obj: Any = None) -> bool:
        return False


@admin.register(Licence)
class LicenceAdmin(_ReadOnly):
    list_display = ["licence_no", "kind", "status", "valid_from", "valid_until", "issued_at"]
    list_filter = ["kind", "status"]
    search_fields = ["licence_no"]


@admin.register(LicenceEvent)
class LicenceEventAdmin(_ReadOnly):
    list_display = ["licence", "type", "at", "actor"]
    list_filter = ["type"]
