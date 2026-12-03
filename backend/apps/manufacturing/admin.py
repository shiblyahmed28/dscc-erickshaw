from typing import Any

from django.contrib import admin

from .models import Speedometer


@admin.register(Speedometer)
class SpeedometerAdmin(admin.ModelAdmin):
    list_display = ("maker", "model_name", "buet_approval_no", "valid_until", "is_active")

    def has_delete_permission(self, request: Any, obj: Any = None) -> bool:
        return False
