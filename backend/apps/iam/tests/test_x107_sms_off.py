"""X10.7 (live check 7): with SMS switched off, a code asked for by text is refused, not
"sent" and never delivered. E-mail keeps working."""

import pytest

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.iam.enums import OtpPurpose
from apps.iam.models import Otp
from apps.iam.services.citizen_accounts import request_code

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("purpose", [OtpPurpose.SIGNUP, OtpPurpose.RESET])
def test_a_code_by_sms_is_refused_while_sms_is_off(purpose):
    settings_store.save_current("SMS_ENABLED", False, group="system")
    with pytest.raises(BusinessRuleError) as exc:
        request_code(purpose=purpose, raw_contact="01712345678", ip=None)
    assert exc.value.code == "OTP_SMS_OFF"
    assert not Otp.objects.exists()


def test_a_code_by_email_still_goes_while_sms_is_off():
    settings_store.save_current("SMS_ENABLED", False, group="system")
    request_code(purpose=OtpPurpose.SIGNUP, raw_contact="rahim.mia@example.com", ip=None)
    assert Otp.objects.filter(channel="EMAIL").count() == 1
