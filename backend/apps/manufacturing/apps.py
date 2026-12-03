from django.apps import AppConfig


class ManufacturingConfig(AppConfig):
    """Manufacturer licence and model approval (X5): the BUET-approved speedometers and the
    manufacturer's application form. The company licence itself is a ``licensing.Licence``."""

    name = "apps.manufacturing"
    label = "manufacturing"
    verbose_name = "প্রস্তুতকারক ও মডেল অনুমোদন"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core import files
        from apps.core.enums import FilePurpose
        from apps.licensing import application_issue, committees
        from apps.workflow import licence_apps
        from apps.workflow.enums import ApplicationType

        from . import application_form, issue, selectors

        licence_apps.register_form(
            ApplicationType.MANUFACTURER_LICENCE,
            clean=application_form.clean_sections,
            check=application_form.check_complete,
        )
        # X5.2: this module issues its licence itself, and tells its applicant of a decision
        maker = ApplicationType.MANUFACTURER_LICENCE
        application_issue.register_issuer(maker, issue.on_issue_stage)
        committees.register_decision_hook(maker, issue.on_decision)
        files.register_access_rule(
            str(FilePurpose.SPEEDOMETER_CERT), selectors.may_read_certificate
        )
