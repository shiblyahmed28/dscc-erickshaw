from django.apps import AppConfig


class LicensingConfig(AppConfig):
    """The shared licensing engine (X3.1): one licence record for every module."""

    name = "apps.licensing"
    label = "licensing"
    verbose_name = "লাইসেন্স"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.person import nid_limits

        from . import application_issue, gates, selectors

        application_issue.register()  # X3.2: the SYSTEM stage action ISSUE_LICENCE
        gates.register()  # X5.2: the gates of a chain with a visit
        # X3.3: a refused or withdrawn application frees its appointments' slots; who may read
        # the pictures of a checklist
        from apps.core import files
        from apps.core.enums import FilePurpose
        from apps.workflow import transitions

        from . import appointments

        transitions.register_end_hook(appointments.cancel_for_application)
        files.register_access_rule(
            str(FilePurpose.CHECKLIST_PHOTO), selectors.may_read_checklist_photo
        )
        # X3.4: committee members read the minutes papers and the documents of their rounds
        for purpose in (
            FilePurpose.COMMITTEE_FILE,
            FilePurpose.APPLICATION_DOC,
            FilePurpose.PERSON_DOC,
        ):
            files.register_access_rule(str(purpose), selectors.may_read_committee_file)
        # X3.2: active licences count toward the per-NID licence limits (X2.6)
        for kind in ("DRIVING", "GARAGE", "CHARGING", "MANUFACTURER"):
            nid_limits.register_part(kind, selectors.active_licences_counter(kind))
        # X10.3 audit (block A4): a live learner permit counts under DRIVING
        nid_limits.register_part("DRIVING", selectors.live_learner_permits)
