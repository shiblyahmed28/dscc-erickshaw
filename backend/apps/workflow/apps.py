from django.apps import AppConfig


class WorkflowConfig(AppConfig):
    name = "apps.workflow"
    label = "workflow"
    verbose_name = "আবেদন ও অনুমোদন"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.person import selectors as person_selectors

        from .selectors import open_applications_of

        # open applications count against the applicant's NID limit (BUSINESS_RULES §6)
        person_selectors.register_registration_counter(open_applications_of)
