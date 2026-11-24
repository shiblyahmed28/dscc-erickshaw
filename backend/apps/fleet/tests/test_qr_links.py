"""QR links (pure functions)."""

from apps.fleet import qr


def test_a_token_is_22_url_safe_characters_and_never_repeats():
    tokens = {qr.new_token() for _ in range(50)}
    assert len(tokens) == 50 and all(len(t) == 22 for t in tokens)


def test_the_qr_url_carries_only_the_opaque_token(settings):
    settings.PUBLIC_BASE_URL = "https://erickshaw.example/"
    assert qr.qr_url("tok") == "https://erickshaw.example/q/tok"
    assert "?" not in qr.qr_url("tok")  # no signature, no data in the link
