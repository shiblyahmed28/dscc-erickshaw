from .base import *
from .base import INSTALLED_APPS, MIDDLEWARE

DEBUG = False
AUDIT_RAISE_ON_FAILURE = True  # a broken audit write must fail tests loudly
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# WhiteNoise serves static files in prod only; runserver/staticfiles handle them here.
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]

INSTALLED_APPS = [*INSTALLED_APPS, "apps.core.testing"]  # ScopedThing for scoping tests
