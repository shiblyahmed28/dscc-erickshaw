"""FX2: the pay request accepted only the four pre-W3.1 channels, so the payment buttons for
EkPay, the banks and DBBL Nexus answered "not a valid choice"."""

from apps.finance import channels
from apps.finance.enums import PayChannel
from apps.finance.payment_serializers import PayRequestSerializer


def test_every_online_channel_of_the_payment_page_can_be_requested():
    offered = [row[0] for row in channels.DEFAULT_CHANNELS if row[5]]
    assert len(offered) == 9
    for code in offered:
        assert PayRequestSerializer(data={"channel": code}).is_valid(), code


def test_offline_and_mock_channels_cannot_be_requested():
    for code in (PayChannel.MOCK, PayChannel.COUNTER, PayChannel.PAY_ORDER, PayChannel.BANK):
        assert not PayRequestSerializer(data={"channel": code}).is_valid(), code
