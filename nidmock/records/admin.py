from django import forms
from django.contrib import admin, messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import path

from . import importing
from .models import NidRecord


class ImportForm(forms.Form):
    file = forms.FileField(label="Excel (.xlsx) or CSV file")


@admin.register(NidRecord)
class NidRecordAdmin(admin.ModelAdmin):
    list_display = ("nid", "name_bn", "name_en", "date_of_birth", "gender", "status")
    list_filter = ("status", "gender")
    search_fields = ("nid", "name_bn", "name_en", "father_name_en", "mother_name_en")
    change_list_template = "admin/records/nidrecord/change_list.html"

    def get_urls(self):
        return [
            path(
                "import/",
                self.admin_site.admin_view(self.import_view),
                name="records_import",
            ),
            path(
                "import/template/",
                self.admin_site.admin_view(self.template_view),
                name="records_template",
            ),
            *super().get_urls(),
        ]

    def template_view(self, request):
        resp = HttpResponse(
            importing.template_xlsx(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = 'attachment; filename="nid_records_template.xlsx"'
        return resp

    def import_view(self, request):
        form = ImportForm(request.POST or None, request.FILES or None)
        problems: list[str] = []
        if request.method == "POST" and form.is_valid():
            upload = form.cleaned_data["file"]
            try:
                count = importing.import_records(upload.name, upload.read())
            except importing.ImportProblem as exc:
                problems = exc.problems
            else:
                messages.success(request, f"{count} records imported.")
                return redirect("admin:records_nidrecord_changelist")
        return render(
            request,
            "admin/records/nidrecord/import.html",
            {**self.admin_site.each_context(request), "form": form, "problems": problems,
             "title": "Import NID records"},
        )  # fmt: skip
