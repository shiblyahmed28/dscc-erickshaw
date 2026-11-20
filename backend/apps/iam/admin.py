from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("email",)
    list_display = ("email", "full_name_en", "full_name_bn", "user_type", "is_active", "is_staff")
    list_filter = ("user_type", "is_active", "is_staff", "is_superuser")
    search_fields = ("email", "full_name_en", "full_name_bn", "phone")
    readonly_fields = ("id", "created_at", "updated_at", "last_login")
    fieldsets = (
        (None, {"fields": ("id", "email", "password", "keycloak_sub")}),
        (
            "Profile",
            {
                "fields": (
                    "user_type",
                    "phone",
                    "full_name_bn",
                    "full_name_en",
                    "job_role",
                    "designation_bn",
                    "designation_en",
                    "preferred_language",
                    "preferred_theme",
                )
            },
        ),
        ("Access", {"fields": ("is_active", "is_staff", "is_superuser")}),
        ("Dates", {"fields": ("last_login", "created_at", "updated_at")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2", "user_type")}),
    )
