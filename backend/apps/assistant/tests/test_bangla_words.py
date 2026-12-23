"""B-057: the assistant's Bangla answers printed "Registered" and "Active"."""

import pytest

from apps.enforcement.enums import CaseStatus
from apps.fleet.enums import RegistrationStatus, VehicleStatus
from apps.licensing.enums import AppointmentPurpose, LicenceKind, LicenceStatus
from apps.reports.values import word, words
from apps.workflow.enums import ApplicationState, ApplicationType


@pytest.mark.parametrize(
    "choices",
    [
        VehicleStatus,
        RegistrationStatus,
        LicenceKind,
        LicenceStatus,
        AppointmentPurpose,
        CaseStatus,
        ApplicationType,
        ApplicationState,
    ],
)
def test_every_code_the_assistant_words_has_a_bangla_word(choices):
    assert [code for code in choices.values if words(code) is None] == []


def test_word_picks_the_language():
    assert word("REGISTERED", "bn") == "নিবন্ধিত"
    assert word("REGISTERED", "en") == "Registered"
    assert word("NOT_A_CODE", "bn", "fallback") == "fallback"
