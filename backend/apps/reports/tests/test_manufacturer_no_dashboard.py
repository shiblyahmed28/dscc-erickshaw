"""ADR-X85: a manufacturer's login read the city's counts, zones and registration numbers."""

import pytest

from apps.iam.models import Permission, Role, RolePermission, UserRole
from apps.iam.testing import organisation_for_role

pytestmark = pytest.mark.django_db

URLS = (
    "/api/v1/reports/kpis/",
    "/api/v1/reports/trends/?metric=registrations&group=day&period=today",
    "/api/v1/reports/activity/",
    "/api/v1/reports/pipeline/",
    "/api/v1/reports/drilldown/registered/",
)


@pytest.mark.parametrize("url", URLS)
def test_a_manufacturer_user_never_reads_the_city_dashboard(api_client, user_factory, url):
    role = Role.objects.create(
        code="maker_custom", name_bn="কাস্টম", name_en="Custom", organisation_kind="MANUFACTURER"
    )
    permission, _ = Permission.objects.get_or_create(
        code="page.dashboard",
        defaults={"module": "reports", "kind": "PAGE", "name_bn": "ড", "name_en": "D"},
    )
    RolePermission.objects.create(role=role, permission=permission)
    user = user_factory(organisation=organisation_for_role(role), user_type="STAFF")
    UserRole.objects.create(user=user, role=role, scope_type="ALL", scope_ids=[])
    api_client.force_authenticate(user=user)
    assert api_client.get(url).status_code == 403
