import os

from .base import *
from .base import INSTALLED_APPS, MIDDLEWARE, env

DEBUG = env.bool("DJANGO_DEBUG", default=True)
INSTALLED_APPS = [*INSTALLED_APPS, "django_extensions"]
# both portals (citizen :8080, officer :8090) call the same API; the ports may be changed in .env
_PORTS = (os.environ.get("CITIZEN_PORT", "8080"), os.environ.get("OFFICER_PORT", "8090"))
_ORIGINS = [f"http://{host}:{port}" for port in _PORTS for host in ("localhost", "127.0.0.1")]
CORS_ALLOWED_ORIGINS = _ORIGINS
CSRF_TRUSTED_ORIGINS = _ORIGINS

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
