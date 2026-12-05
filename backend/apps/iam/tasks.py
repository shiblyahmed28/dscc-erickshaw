import logging

from celery import shared_task

from . import keycloak_admin, services
from .keycloak_admin import KeycloakAdminError

logger = logging.getLogger(__name__)


@shared_task(name="iam.sync_login_events")
def sync_login_events() -> int:
    """Beat task (every minute): copy new Keycloak login events into iam_login_event."""
    try:
        return services.sync_login_events()
    except KeycloakAdminError:
        logger.warning("login event sync skipped: Keycloak admin API unavailable")
        return 0


@shared_task(bind=True, name="iam.mark_citizen_email_verified", max_retries=3)
def mark_citizen_email_verified(self, keycloak_sub: str) -> None:
    """A citizen's first successful email-code login proves the mailbox: set emailVerified."""
    try:
        keycloak_admin.set_email_verified(keycloak_sub, True)
    except KeycloakAdminError as exc:
        raise self.retry(exc=exc, countdown=30 * (self.request.retries + 1)) from exc


@shared_task(
    bind=True,
    name="iam.deliver_message",
    max_retries=3,
    autoretry_for=(Exception,),
    retry_backoff=30,
)
def deliver_message(
    self,
    channel: str,
    target: str,
    text_bn: str,
    text_en: str,
    lang: str,
    purpose: str = "",
) -> None:
    """Send a one-time code or link by email or SMS (kept off the request so the answer is the same
    whether or not a message goes out; retried with backoff on a mail or SMS failure)."""
    from . import otp

    otp.deliver(channel, target, text_bn, text_en, lang=lang, purpose=purpose)


@shared_task(bind=True, name="iam.create_counter_account", max_retries=5)
def create_counter_account(self, person_id: str, actor_id: str | None = None) -> str | None:
    """After a counter application is filed: make the citizen account of the applicant and send
    the set-password link. Idempotent (a person with an account is skipped); retries on Keycloak
    trouble with backoff."""
    from apps.person.models import Person

    from .models import User
    from .services import citizen_accounts

    person = Person.objects.filter(pk=person_id).first()
    if person is None:
        return None
    actor = User.objects.filter(pk=actor_id).first() if actor_id else None
    try:
        user = citizen_accounts.ensure_counter_account(actor=actor, person=person)
    except Exception as exc:  # Keycloak down (ServiceUnavailable) or a mail/SMS hiccup
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1)) from exc
    return str(user.pk) if user else None
