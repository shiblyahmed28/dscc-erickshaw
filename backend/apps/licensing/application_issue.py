"""The SYSTEM stage action ``ISSUE_LICENCE`` (X3.2): the last stage of a licence application.

It creates the licence of the application's kind (``services.issue``) or, for a renewal, extends
the licence it renews (``services.renew``). It is idempotent: an application that already has its
licence (``Licence.source_application``) or its renewal event returns at once.

A manufacturer licence makes a company, two licences and a login, so its module registers an
*issuer* (X5.2, ``manufacturing.issue``). For the other types, what goes on the licence besides
the applicant comes from a *data provider*: the module that owns the form registers one (X6
driving, X7 garage); until then the default reads ``form_data["licence"]`` (``organisation_id``,
``ward_id``, ``subject`` as ``{"app": …, "model": …, "id": …}``, ``parent_id``, ``quota_total``).
"""

from collections.abc import Callable
from typing import Any

from django.apps import apps as django_apps

from . import services
from .models import Licence

Provider = Callable[[Any], dict[str, Any]]
_providers: dict[str, Provider] = {}
# X5.2: a module that issues itself (more than one record, an account, an officer's own step).
# ``issuer(app, step, actor)`` returns True when the licence exists and the stage is done.
Issuer = Callable[[Any, Any, Any], bool]
_issuers: dict[str, Issuer] = {}


def register_issuer(application_type: str, issuer: Issuer) -> None:
    _issuers[application_type] = issuer


def register_provider(application_type: str, provider: Provider) -> None:
    """A module says what its licence carries (organisation, subject, ward, parent, quota)."""
    _providers[application_type] = provider


# types a citizen cannot start until a module registers a provider (a model approval comes from
# the manufacturer portal, X5.3)
NEEDS_MODULE = ("MODEL_APPROVAL",)


def ready_for(application_type: str) -> bool:
    """May an application of this type be started?"""
    return application_type in _providers or application_type not in NEEDS_MODULE


def default_provider(app: Any) -> dict[str, Any]:
    data = dict(((app.form_data or {}).get("licence")) or {})
    out: dict[str, Any] = {}
    if data.get("organisation_id"):
        out["organisation"] = django_apps.get_model("iam", "Organisation").objects.get(
            pk=data["organisation_id"]
        )
    if data.get("ward_id"):
        out["ward"] = django_apps.get_model("geo", "Ward").objects.get(pk=data["ward_id"])
    subject = data.get("subject") or {}
    if subject.get("app") and subject.get("model") and subject.get("id"):
        model = django_apps.get_model(subject["app"], subject["model"])
        out["subject"] = model.objects.get(pk=subject["id"])
    if data.get("parent_id"):
        out["parent"] = Licence.objects.get(pk=data["parent_id"])
    if data.get("quota_total") is not None:
        out["quota_total"] = int(data["quota_total"])
    return out


def _renewed_by(app: Any, licence_id: Any) -> bool:
    """Has this renewal application already extended its licence?"""
    from .enums import LicenceEventType
    from .models import LicenceEvent

    return LicenceEvent.objects.filter(
        licence_id=licence_id, type=LicenceEventType.RENEWED, data__application=str(app.pk)
    ).exists()


def issue_for_application(app: Any, actor: Any) -> Licence:
    """The licence of ``app`` (made now, or the one made before)."""
    from apps.workflow import licence_apps
    from apps.workflow.enums import ApplicationType

    # a reversed or refunded application, renewal or licence fee stops the issue and the renewal
    # (X10.3 audit, X3.2); the modules check their own stage fees as well. A repeat after the
    # licence was made returns it unchanged.
    if app.type == ApplicationType.LICENCE_RENEWAL:
        renews = ((app.form_data or {}).get("licence") or {}).get("renews")
        if not _renewed_by(app, renews):
            licence_apps.assert_fees_stand(app)
        return services.renew(actor=actor, licence=renews, application=app)
    made = Licence.objects.filter(source_application=app).first()
    if made is not None:
        return made
    licence_apps.assert_fees_stand(app)
    data = _providers.get(app.type, default_provider)(app)
    return services.issue(
        actor=actor,
        kind=data.pop("kind", licence_apps.LICENCE_KIND[app.type]),
        holder_person=app.applicant_person,
        source_application=app,
        **data,
    )


def register() -> None:
    """Install the SYSTEM action (called from ``LicensingConfig.ready``)."""
    from apps.workflow import engine

    @engine.system_action("ISSUE_LICENCE")
    def _issue_licence(app: Any, step: Any, actor: Any) -> bool:
        issuer = _issuers.get(app.type)
        if issuer is not None:
            return issuer(app, step, actor)
        issue_for_application(app, actor)
        return True
