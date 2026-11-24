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

# Deterministic, obviously fake keys (never used outside tests).
# base64 of 32 ASCII bytes; fake, tests only
PII_ENCRYPTION_KEY = "dGVzdC1rZXktMzItYnl0ZXMtdGVzdC1rZXktMzItYnk="  # gitleaks:allow
PII_KEY_ID = 1
PII_OLD_KEYS = ""
PII_HASH_PEPPER = "test-pepper-not-secret"
# Ed25519 seed (base64 of 32 ASCII bytes); fake, tests only
QR_SIGNING_PRIVATE_KEY = "dGVzdC1xci1zZWVkLTMyLWJ5dGVzLXRlc3QtcXItc2U="  # gitleaks:allow
NID_VERIFY_MODE = "manual"
NID_MOCK_DELAY_SECONDS = 0
NID_VERIFY_PROVIDER = "mock"
NIDMOCK_URL = "http://nidmock.test"
NIDMOCK_API_KEY = "test-key"
NIDMOCK_TIMEOUT_SECONDS = 1
