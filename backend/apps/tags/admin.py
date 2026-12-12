from django.contrib import admin

from .models import Tag, TagBatch, TagEvent


class ReadOnly(admin.ModelAdmin):
    """History is never edited or deleted (rule 6); every change goes through the services."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(TagBatch, ReadOnly)
admin.site.register(Tag, ReadOnly)
admin.site.register(TagEvent, ReadOnly)
