"""Enforcement admin (W10.1)."""

from typing import Any

from django.contrib import admin

from .models import EnfCase, EnfEvidence, EnfOffenceFine, EnfOffenceType


@admin.register(EnfOffenceType)
class EnfOffenceTypeAdmin(admin.ModelAdmin):
    list_display = ["offence_code", "title_en", "rule_ref", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["offence_code", "title_en", "title_bn"]


@admin.register(EnfOffenceFine)
class EnfOffenceFineAdmin(admin.ModelAdmin):
    """Read-only here: fines change through Police settings (versioned and audited, X1.3)."""

    list_display = ["code", "fine_amount", "repeat_amount", "vat_applicable", "effective_from"]
    search_fields = ["code"]

    def has_add_permission(self, request: Any) -> bool:
        return False

    def has_change_permission(self, request: Any, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: Any, obj: Any = None) -> bool:
        return False


@admin.register(EnfCase)
class EnfCaseAdmin(admin.ModelAdmin):
    list_display = [
        "case_no",
        "offence_type",
        "status",
        "fine_amount",
        "police_division",
        "filed_at",
    ]
    list_filter = ["status", "police_division"]
    search_fields = ["case_no", "offence_type__offence_code"]
    # the amount and its invoice are fixed when the case is filed (X1.3)
    readonly_fields = [
        "case_no",
        "filed_at",
        "filed_by",
        "fine_amount",
        "fine_invoice",
        "offence_fine",
        "is_repeat",
        "status",
    ]


@admin.register(EnfEvidence)
class EnfEvidenceAdmin(admin.ModelAdmin):
    list_display = ["case", "file", "captured_at", "captured_by"]
    list_filter = ["captured_at"]
    readonly_fields = ["case", "file", "sha256", "captured_at", "captured_by"]
