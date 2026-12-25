"""Where the link of a message leads (B-097, walk 2026-12-26): the mails to officers and companies
opened ``<citizen portal>/licences/…``, a page that does not exist."""

import inspect
import re

import pytest

from apps.iam.enums import OrganisationKind, UserType
from apps.iam.models import Organisation, User
from apps.notify import audiences, catalogue, services


def test_every_link_of_an_officer_is_an_address_of_the_officer_portal():
    source = inspect.getsource(catalogue)
    paths = re.findall(r'officer_path\s*=\s*\(?\s*f?"([^"]+)"', source)
    assert len(paths) > 20
    assert [p for p in paths if not p.startswith("/officer/")] == []
    assert [
        p for p in re.findall(r'citizen_path=f?"([^"]+)"', source) if p[:9] != "/citizen/"
    ] == []


@pytest.mark.django_db
def test_a_company_user_is_sent_to_the_page_of_the_company(settings):
    settings.OFFICER_BASE_URL = "http://officer.test"
    company = Organisation.objects.create(
        code="MFR-LINK", name_en="Link Motors", name_bn="লিংক", kind=OrganisationKind.MANUFACTURER
    )
    maker = User.objects.create_user(
        "maker.link@example.test", "pw-12345-test", user_type=UserType.STAFF, organisation=company
    )
    officer = User.objects.create_user(
        "officer.link@example.test", "pw-12345-test", user_type=UserType.STAFF
    )
    ctx = catalogue.EventContext(
        values={},
        officer_path="/officer/licences/1",
        citizen_path="/citizen/licences",
        company_path="/officer/manufacturer/models",
    )

    def link(user: User) -> str:
        return services._recipient_values(ctx, audiences.for_user(user))["link"]

    assert link(maker) == "http://officer.test/officer/manufacturer/models"
    assert link(officer) == "http://officer.test/officer/licences/1"
