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

        from apps.person import nid_limits
        from apps.person.enums import NidLimitKind

        from .limits import erickshaw_counter

        # X2.6: the local e-rickshaw count of the NidLimitService
        nid_limits.register_counter(NidLimitKind.ERICKSHAW, erickshaw_counter)
        # X3.2: open licence applications count toward the licence kinds' limits
        from .licence_apps import NID_KIND, open_applications_counter

        # X10.3 audit (block A4): every licence kind, not only those of ``NID_KIND`` — a charging
        # point is applied for on the garage application (its ticks), so CHARGING must count too
        for kind in sorted({*NID_KIND.values(), NidLimitKind.CHARGING}):
            nid_limits.register_part(kind, open_applications_counter(kind))

        from . import appeals, issuance, open_requests, rejection, timeline  # noqa: F401

        timeline.register()

        from apps.person import services as person_services

        from . import flags

        # X11 (I-34): a verified NID ends the "NID not verified" flag
        person_services.register_nid_verified_hook(flags.on_nid_verified)

        from . import transitions, typed_vehicles

        # a withdrawn or cancelled application frees the numbers of its typed chassis
        transitions.register_end_hook(typed_vehicles.on_end)

        from apps.finance import invoices

        from . import engine, forms

        # W5.2: the paid form fee issues the application number
        invoices.register_paid_hook(forms.on_invoice_paid)
        # W5.1: a paid invoice moves its payment step on (inside the paid transaction)
        invoices.register_paid_hook(engine.on_invoice_paid)
        # X3.2: a paid licence application fee opens the form
        from . import licence_apps

        invoices.register_paid_hook(licence_apps.on_invoice_paid)
        # W7 audit: a reversed registration or form fee moves the application back / flags it
        from . import reversals

        invoices.register_reversed_hook(reversals.on_invoice_reversed)

        from apps.fleet import profiles

        from .selectors import applications_for_profile, documents_for_profile, photo_for_profile

        profiles.register_applications_provider(applications_for_profile)
        profiles.register_documents_provider(documents_for_profile)
        profiles.register_photo_provider(photo_for_profile)
