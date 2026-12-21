"""X18 G-002 / B-012: a name with brackets, a slash or an ampersand reaches Keycloak cleaned.

The real server refused these with 400 and the app answered "service unavailable" with no account
made (probed against the QA realm on 2026-12-22)."""

import pytest

from apps.iam import keycloak_admin as kc


@pytest.mark.parametrize(
    ("typed", "sent"),
    [
        ("Karim (Rahim)", "Karim Rahim"),
        ("Rahim/Karim", "Rahim Karim"),
        ("Rahim & Sons", "Rahim Sons"),
        ("Rahim <b>x</b>", "Rahim b x b"),
        ("Md. Abdul-Karim", "Md. Abdul-Karim"),
        ("D'Souza", "D'Souza"),
        ("A" * 300, "A" * 255),
        ("Karim\u0000 X", "Karim X"),
    ],
)
def test_clean_name(typed, sent):
    assert kc.clean_name(typed) == sent


def test_the_bangla_name_is_kept_whole():
    name = "মোহাম্মদ আব্দুল করিম"
    assert kc.clean_name(name) == name


def test_create_and_update_send_the_cleaned_name(monkeypatch):
    sent = []

    class R:
        headers = {"Location": "/users/abc"}

    def fake(method, path, **kw):
        sent.append(kw["json"])
        return R()

    monkeypatch.setattr(kc, "_request", fake)
    kc.create_user(email="a@example.com", first_name="Karim (Rahim)", last_name="X/Y")
    kc.update_user("abc", first_name="A (B)", last_name="C&D")
    kc.update_login("abc", first_name="E [F]")
    assert [(b.get("firstName"), b.get("lastName")) for b in sent] == [
        ("Karim Rahim", "X Y"),
        ("A B", "C D"),
        ("E F", None),
    ]
