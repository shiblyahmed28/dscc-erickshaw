"""X13.1 review: the Django admin cannot edit or delete the registry (rule 6)."""

import pytest
from django.contrib import admin

from apps.tags.models import Tag, TagBatch, TagEvent

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("model", [TagBatch, Tag, TagEvent])
def test_the_admin_shows_the_registry_but_changes_nothing(model, rf, django_user_model):
    model_admin = admin.site._registry[model]
    request = rf.get("/")
    request.user = django_user_model.objects.create_superuser("su@dscc.local", "pw-12345-test")
    assert model_admin.has_view_permission(request)
    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request)
    assert not model_admin.has_delete_permission(request)
