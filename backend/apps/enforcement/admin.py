"""Enforcement admin (W10.1)."""

from django.contrib import admin

from .models import EnfCase, EnfEvidence, EnfOffenceType


@admin.register(EnfOffenceType)
class EnfOffenceTypeAdmin(admin.ModelAdmin):
    list_display = ["offence_code", "title_en", "fine_amount", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["offence_code", "title_en", "title_bn"]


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
    readonly_fields = ["case_no", "filed_at", "filed_by"]


@admin.register(EnfEvidence)
class EnfEvidenceAdmin(admin.ModelAdmin):
    list_display = ["case", "file", "captured_at", "captured_by"]
    list_filter = ["captured_at"]
    readonly_fields = ["case", "file", "sha256", "captured_at", "captured_by"]
