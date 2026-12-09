from django.contrib import admin

from .models import AssistantLog


@admin.register(AssistantLog)
class AssistantLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "audience", "lang", "intent", "confidence", "answered")
    list_filter = ("audience", "lang", "answered")
    readonly_fields = [f.name for f in AssistantLog._meta.fields]

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object = None) -> bool:
        return False
