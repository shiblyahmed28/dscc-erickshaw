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
