from django.contrib import admin

from .models import (
    InspectionBooking,
    InspectionPlace,
    InspectionSlot,
    PoliceDivision,
    PoliceDivisionWard,
)

admin.site.register(PoliceDivision)
admin.site.register(PoliceDivisionWard)
admin.site.register(InspectionPlace)
admin.site.register(InspectionSlot)
admin.site.register(InspectionBooking)
