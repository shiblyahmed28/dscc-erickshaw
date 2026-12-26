from .base import *
from .base import env

DEBUG = False
DEMO_DATES_POSSIBLE = False  # demonstration aids never run in production (hard rule 18)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
# An install reached over plain HTTP (demo, or TLS ended by a proxy that does not forward the
# scheme) sets DJANGO_SECURE_SSL_REDIRECT=false and DJANGO_SECURE_COOKIES=false; HTTPS installs keep
# the defaults. The compose file derives both from the scheme of PUBLIC_BASE_URL.
SESSION_COOKIE_SECURE = env.bool("DJANGO_SECURE_COOKIES", default=True)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_HSTS_SECONDS = 31536000 if SESSION_COOKIE_SECURE else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = SESSION_COOKIE_SECURE
SECURE_CONTENT_TYPE_NOSNIFF = True
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
CORS_ALLOWED_ORIGINS = env.list("DJANGO_CORS_ALLOWED_ORIGINS", default=[])

# NIDs cannot be stored or looked up without these: refuse to start rather than fail on first use.
from django.core.exceptions import ImproperlyConfigured  # noqa: E402

if not PII_ENCRYPTION_KEY or not PII_HASH_PEPPER:
    raise ImproperlyConfigured("PII_ENCRYPTION_KEY and PII_HASH_PEPPER must be set in production.")

if not RIDE_JWT_KEY_IS_SET or len(RIDE_JWT_SIGNING_KEY) < 32:
    raise ImproperlyConfigured(
        "RIDE_JWT_SIGNING_KEY must be set in production, 32 characters or more "
        "(openssl rand -hex 32)."
    )

if TAG_SIMULATOR_ENABLED and not env.bool("TAG_ALLOW_SIMULATOR", default=False):
    raise ImproperlyConfigured(
        "TAG_SIMULATOR_ENABLED makes fake tags and test keys: it is a development tool. "
        "A demo install sets TAG_ALLOW_SIMULATOR=true as well; a real one never does."
    )

if KEYCLOAK_EXTRA_ISSUERS:
    raise ImproperlyConfigured(
        "KEYCLOAK_EXTRA_ISSUERS is a development tool for testing a phone: remove it in production."
    )

if env.str("EMAIL_MODE", default="mailpit") == "mailpit":
    raise ImproperlyConfigured(
        "EMAIL_MODE=mailpit is a development tool: use EMAIL_MODE=gmail in production."
    )

from integrations.payments import validate_payment_mode  # noqa: E402

try:
    validate_payment_mode(PAYMENT_MODE, allow_mock=env.bool("PAYMENT_ALLOW_MOCK", default=False))
except ValueError as exc:
    raise ImproperlyConfigured(str(exc)) from exc

from integrations.sms import validate_sms_mode  # noqa: E402

try:
    validate_sms_mode(
        env.str("SMS_PROVIDER", default="mock"),
        allow_mock=env.bool("SMS_ALLOW_MOCK", default=False),
    )
except ValueError as exc:
    raise ImproperlyConfigured(str(exc)) from exc
