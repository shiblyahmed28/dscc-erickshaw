"""How a message shows its values (X11, I-39)."""

from apps.core.messages import message_pair


def test_a_record_number_keeps_its_digits_in_the_bangla_message():
    bn, en = message_pair("CASE_POSSIBLE_DUPLICATE", cases="CASE-2026-000085")
    assert "CASE-2026-000085" in bn and "CASE-2026-000085" in en


def test_a_count_is_written_in_bangla_digits():
    bn, _ = message_pair("NID_LIMIT_EXCEEDED", count=5, limit=5)
    assert "5" not in bn and "৫" in bn
