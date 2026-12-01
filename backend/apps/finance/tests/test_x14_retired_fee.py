"""X1.4: the retired OWNER_INFO_CHANGE fee cannot be billed or switched on; old rows stay."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.finance import fees, invoices, services
from apps.finance.enums import InvoiceKind
from apps.finance.models import FeeType, Invoice

pytestmark = pytest.mark.django_db
CODE = "OWNER_INFO_CHANGE"


@pytest.fixture(autouse=True)
def seeded():
    call_command("seed_fees", verbosity=0)


def test_it_is_seeded_switched_off_and_kept():
    row = FeeType.objects.get(code=CODE)
    assert row.is_active is False and "Retired" in row.note_en


def test_it_cannot_be_billed_even_if_a_row_is_active(django_user_model):
    FeeType.objects.filter(code=CODE).update(is_active=True)
    fees.bump_version()
    user = django_user_model.objects.create_user("r@dscc.local", "pw-12345-test")
    with pytest.raises(BusinessRuleError) as e:
        invoices.create_invoice(actor=user, kind=InvoiceKind.MANUAL, lines=[(CODE, 1)])
    assert e.value.code == "FEE_NOT_CONFIGURED"
    assert not Invoice.objects.exists()


def test_it_cannot_be_changed_or_switched_on_again(django_user_model):
    user = django_user_model.objects.create_user("s@dscc.local", "pw-12345-test")
    with pytest.raises(BusinessRuleError) as e:
        services.change_fee(
            actor=user,
            code=CODE,
            amount="10",
            effective_from=timezone.localdate() + timedelta(days=2),
            gazette_ref="x",
            reason="x",
            is_active=True,
        )
    assert e.value.code == "FEE_RETIRED"
    with pytest.raises(BusinessRuleError) as e:
        services.edit_future_fee(
            actor=user, fee=FeeType.objects.get(code=CODE), reason="x", is_active=True
        )
    assert e.value.code == "FEE_RETIRED"
