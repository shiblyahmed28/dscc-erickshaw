from typing import Any, cast

import pytest
from django.db import models

from apps.core.models import BaseModel, MasterModel
from apps.iam.models import User


def test_base_model_is_abstract_with_uuid_pk_and_timestamps():
    assert BaseModel._meta.abstract and MasterModel._meta.abstract
    pk = BaseModel._meta.get_field("id")
    assert isinstance(pk, models.UUIDField) and pk.primary_key and not pk.editable
    assert BaseModel._meta.get_field("created_at").auto_now_add
    assert BaseModel._meta.get_field("updated_at").auto_now


@pytest.mark.parametrize("name", ["created_by", "updated_by"])
def test_actor_columns_are_nullable_protected_and_hidden(name):
    field = cast(Any, BaseModel._meta.get_field(name))
    assert field.null and not field.editable
    assert (
        field.remote_field.on_delete is models.PROTECT
    )  # history is never deleted (AGENTS.md §5.6)
    assert field.remote_field.related_name == "+"
    assert field.remote_field.model == "iam.User" or field.remote_field.model is User


def test_master_model_is_active_by_default():
    field = MasterModel._meta.get_field("is_active")
    assert field.default is True
    assert "is_active" not in {f.name for f in BaseModel._meta.get_fields()}
