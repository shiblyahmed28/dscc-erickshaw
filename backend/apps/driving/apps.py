from django.apps import AppConfig


class DrivingConfig(AppConfig):
    """The driving licence module (X6): the learner permit application, its verification, the
    permit itself and the driving exam.

    The permit is a ``licensing.Licence`` of the kind ``LEARNER``. The exam (X6.2) runs on the
    X3.3 engine (the exam centre, the slot and the score sheet); the module owns the attempt
    and the retake rules, and registers its own gate.
    """

    name = "apps.driving"
    label = "driving"
    verbose_name = "ড্রাইভিং লাইসেন্স"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.licensing import application_issue
        from apps.workflow import licence_apps
        from apps.workflow.enums import ApplicationType

        from . import application_form, gates, issue, notifications, services  # noqa: F401 (the subscribers)

        licence_apps.register_form(
            ApplicationType.DRIVING_LICENCE,
            clean=application_form.clean_sections,
            check=application_form.check_complete,
            eligible=services.assert_person_eligible,
            on_submit=services.open_driver_profile,
        )
        application_issue.register_issuer(ApplicationType.DRIVING_LICENCE, issue.on_issue_stage)
        gates.register()  # X6.2: the gate of the exam stage
