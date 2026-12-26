from django.contrib import admin

from .models import (
    DriverVehicleLink,
    EmergencyContact,
    Place,
    Quote,
    RideAccount,
    RideDevice,
    RideDriver,
    ServiceArea,
    Tariff,
)


class ReadOnly(admin.ModelAdmin):
    """Every change goes through the services, which write the audit log."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# the refresh tokens are left out: even their hashes are nobody's business
for model in (
    Tariff,
    ServiceArea,
    Place,
    Quote,
    RideAccount,
    RideDevice,
    EmergencyContact,
    RideDriver,
    DriverVehicleLink,
):
    admin.site.register(model, ReadOnly)
