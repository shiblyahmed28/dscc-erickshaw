from .base import *
from .base import INSTALLED_APPS, MIDDLEWARE, env

DEBUG = env.bool("DJANGO_DEBUG", default=True)
INSTALLED_APPS = [*INSTALLED_APPS, "django_extensions"]
CORS_ALLOWED_ORIGINS = ["http://localhost:8080", "http://127.0.0.1:8080"]
CSRF_TRUSTED_ORIGINS = ["http://localhost:8080", "http://127.0.0.1:8080"]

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
