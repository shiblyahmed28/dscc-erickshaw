from django import forms
from django.contrib import admin
from django.db.models import Count as N
from django.db.models import Sum

from .models import KINDS, City, Count


class CityForm(forms.ModelForm):
    new_api_key = forms.CharField(
        required=False,
        widget=forms.PasswordInput(render_value=False),
        help_text="Leave empty to keep the current key. Only a hash of it is stored.",
    )

    class Meta:
        model = City
        fields = ("code", "name_bn", "name_en", "is_active")


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    form = CityForm
    list_display = ("code", "name_bn", "name_en", "is_active", "has_key", "reported_hashes")
    readonly_fields = ()

    @admin.display(boolean=True, description="API key set")
    def has_key(self, obj: City) -> bool:
        return bool(obj.api_key_hash)

    @admin.display(description="NID hashes reported")
    def reported_hashes(self, obj: City) -> int:
        return obj.counts.filter(count__gt=0).count()

    def save_model(self, request, obj, form, change):
        if form.cleaned_data.get("new_api_key"):
            obj.set_key(form.cleaned_data["new_api_key"])
        super().save_model(request, obj, form, change)


@admin.register(Count)
class CountAdmin(admin.ModelAdmin):
    list_display = ("city", "kind", "short_hash", "count", "updated_at")
    list_filter = ("city", "kind")
    # no search by hash: it would put a hash in the address bar and the access log
    change_list_template = "admin/hub/count/change_list.html"

    @admin.display(description="NID hash")
    def short_hash(self, obj: Count) -> str:
        return f"{obj.nid_hash[:16]}…"

    def changelist_view(self, request, extra_context=None):
        """Totals per city and kind above the list (what each city reported)."""
        sums = {
            (r["city__code"], r["kind"]): (r["total"], r["hashes"])
            for r in Count.objects.filter(count__gt=0)
            .values("city__code", "kind")
            .annotate(total=Sum("count"), hashes=N("id"))
        }
        cities = list(City.objects.order_by("code"))
        table = [
            {
                "city": c,
                "cells": [sums.get((c.code, k), (0, 0)) for k in KINDS],
            }
            for c in cities
        ]
        extra = {"hub_kinds": KINDS, "hub_totals": table, **(extra_context or {})}
        return super().changelist_view(request, extra_context=extra)
