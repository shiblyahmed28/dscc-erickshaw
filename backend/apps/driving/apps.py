from django.apps import AppConfig


class DrivingConfig(AppConfig):
    """The driving licence module (X6): the learner permit application, its verification and
    the permit itself. The permit is a ``licensing.Licence`` of the kind ``LEARNER``."""

    name = "apps.driving"
    label = "driving"
    verbose_name = "ড্রাইভিং লাইসেন্স"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.licensing import application_issue
        from apps.workflow import licence_apps
        from apps.workflow.enums import ApplicationType

        from . import application_form, issue, notifications  # noqa: F401 (the subscribers)

        licence_apps.register_form(
            ApplicationType.DRIVING_LICENCE,
            clean=application_form.clean_sections,
            check=application_form.check_complete,
        )
        application_issue.register_issuer(ApplicationType.DRIVING_LICENCE, issue.on_issue_stage)
