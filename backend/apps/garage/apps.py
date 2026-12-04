from typing import Any

from django.apps import AppConfig


def _limit_kinds_of(form_data: Any) -> list[str]:
    """The per-NID limit kinds of a garage application. Before the form is filled (the
    application is created and the fee is paid) the ticks are unknown: the application then takes
    a place of **both** kinds, so a person who is already at the limit of either one is refused
    before they fill the form."""
    from . import enums
    from .application_form import wanted_of

    sections = (form_data or {}).get("sections") or {}
    if not sections:
        return list(enums.LIMIT_KINDS)
    wants = wanted_of(sections)
    out: list[str] = []
    if wants["wants_garage"]:
        out.append(enums.KIND_GARAGE)
    if wants["wants_charging"]:
        out.append(enums.KIND_CHARGING)
    return out


class GarageConfig(AppConfig):
    """The garage and charging point licence module (X7): the application, its verification, the
    site visit and the licences themselves.

    One application covers a garage **and/or** a charging point (REVISION_X §8.4). The permit is
    a ``licensing.Licence`` of the kind ``GARAGE`` or ``CHARGING``; X7.1 builds the application,
    the form, the limits and the verification, and X7.2 the site visit and the licences.
    """

    name = "apps.garage"
    label = "garage"
    verbose_name = "গ্যারেজ ও চার্জিং লাইসেন্স"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.workflow import licence_apps
        from apps.workflow.enums import ApplicationType

        from . import application_form, notifications  # noqa: F401 (the subscribers)

        licence_apps.register_form(
            ApplicationType.GARAGE_LICENCE,
            clean=application_form.clean_sections,
            check=application_form.check_complete,
        )
        # X7.1: the application takes a place of the garage **and/or** the charging limit,
        # depending on the ticks (REVISION_X §6, §8.4)
        licence_apps.register_limit_kinds(ApplicationType.GARAGE_LICENCE, _limit_kinds_of)
