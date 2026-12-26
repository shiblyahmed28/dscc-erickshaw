import os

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

# X18 B-004: the tests keep their files in a bucket of their own, so they never mix with (or leave
# objects without a row in) the bucket the running stack uses; conftest.py creates it.
S3_BUCKET = f"{S3_BUCKET}-test"

# WhiteNoise serves static files in prod only; runserver/staticfiles handle them here.
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]

INSTALLED_APPS = [*INSTALLED_APPS, "apps.core.testing"]  # ScopedThing for scoping tests

# Deterministic, obviously fake keys (never used outside tests).
# base64 of 32 ASCII bytes; fake, tests only
PII_ENCRYPTION_KEY = "dGVzdC1rZXktMzItYnl0ZXMtdGVzdC1rZXktMzItYnk="  # gitleaks:allow
PII_KEY_ID = 1
PII_OLD_KEYS = ""
PII_HASH_PEPPER = "test-pepper-not-secret"
TAG_SIMULATOR_ENABLED = True  # X13.1: tests use the fixed test keys
TAG_KEYS_FILE = ""
NID_VERIFY_MODE = "manual"
NID_MOCK_DELAY_SECONDS = 0
NID_VERIFY_PROVIDER = "mock"
NIDMOCK_URL = "http://nidmock.test"
NIDMOCK_API_KEY = "test-key"
NIDMOCK_TIMEOUT_SECONDS = 1
# X2.6: the national hub is the in-memory mock unless a test switches HUB_ENABLED on
NATIONAL_NID_PEPPER = "test-national-pepper-not-secret"
HUB_ENABLED = False
HUB_URL = "http://hub.test"
HUB_API_KEY = "test-hub-key"
HUB_TIMEOUT_SECONDS = 1
HUB_FAIL_MODE = "ALLOW"
HUB_CACHE_SECONDS = 0
HUB_DOWN_SECONDS = 0

COUNTER_ACCOUNTS_ENABLED = False  # tests of the counter account turn it on

# X10.7: no real SMS from automated tests. A developer's .env may name the real gateway and hold
# its key (the live checks need that), so the mock is fixed here; a test of the adapter sets
# its own fake values.
SMS_PROVIDER = "mock"
SMS_API_URL = SMS_API_KEY = SMS_API_SECRET = SMS_SENDER_ID = ""
SMS_ONLY_TO = ""
SMS_LOW_CREDIT_ALERT_EMAIL = ""

# RD1.3: one place in Redis per test worker, and sockets in memory
RIDE_LIVE_PREFIX = f"test-{os.environ.get('PYTEST_XDIST_WORKER', 'one')}"
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
FCM_ENABLED = False
FCM_CREDENTIALS_FILE = ""
