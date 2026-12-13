from django.contrib import admin

from .models import HomeVersion


class ReadOnly(admin.ModelAdmin):
    """A published version is never edited or deleted (rule 6)."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(HomeVersion, ReadOnly)
