import os

from .base import *
from .base import (
    DATABASES,
    INSTALLED_APPS,
    MIDDLEWARE,
    OTP_MAX_PER_IP_PER_HOUR,
    SIGNUP_MAX_PER_IP_PER_HOUR,
    env,
)

DEBUG = env.bool("DJANGO_DEBUG", default=True)
TAG_SIMULATOR_ENABLED = env.bool("TAG_SIMULATOR_ENABLED", default=True)  # X13.1: fake tags
INSTALLED_APPS = [*INSTALLED_APPS, "django_extensions"]
# both portals call the same API; their ports come from .env
_PORTS = (os.environ.get("CITIZEN_PORT", "8080"), os.environ.get("OFFICER_PORT", "8090"))
_ORIGINS = [f"http://{host}:{port}" for port in _PORTS for host in ("localhost", "127.0.0.1")]
CORS_ALLOWED_ORIGINS = _ORIGINS
CSRF_TRUSTED_ORIGINS = _ORIGINS

# runserver starts a thread for every request and each thread keeps its own connection while
# CONN_MAX_AGE is above 0, so a few parallel clients ran PostgreSQL out of connections ("too many
# clients", answered as HTTP 500; found by schemathesis, B-024). Production (gunicorn) keeps 60.
DATABASES = {"default": {**DATABASES["default"], "CONN_MAX_AGE": 0}}

# WhiteNoise serves static files in prod only; runserver/staticfiles handle them here.
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]

# Dev only: browsable API / admin tooling may also use the Django session.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.iam.authentication.KeycloakJWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
}

# Local development only (decision D7): the e2e suite signs up many citizens from one address.
# The limit per contact and the resend wait are the same everywhere.
OTP_MAX_PER_IP_PER_HOUR = env.int("OTP_MAX_PER_IP_PER_HOUR", default=OTP_MAX_PER_IP_PER_HOUR)
SIGNUP_MAX_PER_IP_PER_HOUR = env.int(
    "SIGNUP_MAX_PER_IP_PER_HOUR", default=SIGNUP_MAX_PER_IP_PER_HOUR
)
