from django.contrib import admin

from .models import Place, Quote, ServiceArea, Tariff


class ReadOnly(admin.ModelAdmin):
    """Every change goes through the services, which write the audit log."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


for model in (Tariff, ServiceArea, Place, Quote):
    admin.site.register(model, ReadOnly)
