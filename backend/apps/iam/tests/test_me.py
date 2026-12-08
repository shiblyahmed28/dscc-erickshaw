import pytest

from apps.iam.models import User

pytestmark = pytest.mark.django_db
ME = "/api/v1/iam/me/"
PREFS = "/api/v1/iam/me/preferences/"


@pytest.fixture
def staff(jwks, make_token, auth_client):
    user = User.objects.create_user(
        "officer@dscc.local",
        "pw-12345-test",
        keycloak_sub="o-1",
        full_name_bn="অফিসার",
        full_name_en="Officer",
    )
    return user, auth_client(make_token(sub="o-1", email="officer@dscc.local"))


def test_me_shape(staff):
    user, client = staff
    body = client.get(ME).json()
    assert body == {
        "id": str(user.id),
        "email": "officer@dscc.local",
        "full_name_bn": "অফিসার",
        "full_name_en": "Officer",
        "designation_bn": "",
        "designation_en": "",
        "rank_bn": "",
        "rank_en": "",
        "organisation": {
            "id": str(user.organisation_id),
            "code": "DSCC",
            "kind": "DSCC",
            "name_bn": "ঢাকা দক্ষিণ সিটি কর্পোরেশন",
            "name_en": "Dhaka South City Corporation",
            "header_text_bn": "",
            "header_text_en": "",
            "logo_url": None,
        },
        "roles": [],
        "unit": None,
        "contacts": {"email": True, "mobile": False},  # W2.1
        "user_type": "STAFF",
        "preferred_language": "BN",
        "preferred_theme": "DSCC",
        "permissions": [],
        "scopes": {},
        "all_scope_codes": [],
        "is_super_admin": False,
        "demo_any_inspection_date": False,  # ADR-X93, temporary
    }


def test_me_requires_authentication(api_client):
    resp = api_client.get(ME)
    assert resp.status_code == 401
    assert resp.json()["type"] == "permission"
    assert resp.json()["code"] == "not_authenticated"
    assert resp.json()["request_id"] == resp["X-Request-ID"]


def test_preferences_patch_accepts_lowercase_and_persists(staff):
    user, client = staff
    resp = client.patch(
        PREFS, {"preferred_language": "en", "preferred_theme": "dark"}, format="json"
    )
    assert resp.status_code == 200
    assert resp.json()["preferred_language"] == "EN"
    assert resp.json()["preferred_theme"] == "DARK"
    user.refresh_from_db()
    assert (user.preferred_language, user.preferred_theme) == ("EN", "DARK")


def test_preferences_partial_update(staff):
    user, client = staff
    client.patch(PREFS, {"preferred_theme": "light"}, format="json")
    user.refresh_from_db()
    assert user.preferred_theme == "LIGHT" and user.preferred_language == "BN"


@pytest.mark.parametrize(
    "payload",
    [{}, {"preferred_language": "fr"}, {"preferred_theme": "neon"}, {"preferred_language": ""}],
)
def test_preferences_validation(staff, payload):
    _, client = staff
    resp = client.patch(PREFS, payload, format="json")
    assert resp.status_code == 400
    assert resp.json()["type"] == "validation"


def test_preferences_require_authentication(api_client):
    assert api_client.patch(PREFS, {"preferred_language": "en"}, format="json").status_code == 401


def test_me_returns_permissions_and_scopes(staff, grant):
    from apps.iam.enums import ScopeType

    user, client = staff
    zone = "11111111-1111-1111-1111-111111111111"
    office = "22222222-2222-2222-2222-222222222222"
    grant(user, "page.dashboard", "page.map")  # ALL
    grant(user, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[zone])
    grant(user, "page.vehicles", scope_type=ScopeType.OFFICE, scope_ids=[office])
    body = client.get(ME).json()
    assert body["permissions"] == ["page.dashboard", "page.map", "page.vehicles"]
    assert body["all_scope_codes"] == ["page.dashboard", "page.map"]
    assert body["scopes"] == {
        "page.vehicles": [
            {"type": "OFFICE", "ids": [office]},
            {"type": "OP_ZONE", "ids": [zone]},
        ]
    }
