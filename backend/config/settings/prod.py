from .base import *
from .base import env

DEBUG = False
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
CORS_ALLOWED_ORIGINS = env.list("DJANGO_CORS_ALLOWED_ORIGINS", default=[])

# NIDs cannot be stored or looked up without these: refuse to start rather than fail on first use.
from django.core.exceptions import ImproperlyConfigured  # noqa: E402

if not PII_ENCRYPTION_KEY or not PII_HASH_PEPPER:
    raise ImproperlyConfigured("PII_ENCRYPTION_KEY and PII_HASH_PEPPER must be set in production.")
