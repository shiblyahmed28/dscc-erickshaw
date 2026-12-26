"""Base settings. Environment-specific modules (dev, test, prod) import from here."""

import hashlib
from pathlib import Path

import environ
from celery.schedules import crontab

from ._email import email_settings

BASE_DIR = Path(__file__).resolve().parent.parent.parent
env = environ.Env()

SECRET_KEY = env.str("DJANGO_SECRET_KEY", default="insecure-dev-only-change-me")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "backend"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    # third party
    "rest_framework",
    "drf_spectacular",
    "django_filters",
    "corsheaders",
    "storages",
    # project apps
    "apps.core",
    "apps.iam",
    "apps.geo",
    "apps.person",
    "apps.fleet",
    "apps.compliance",
    "apps.police",
    "apps.workflow",
    "apps.finance",
    "apps.ops",
    "apps.notify",
    "apps.reports",
    "apps.enforcement",
    "apps.licensing",
    "apps.manufacturing",
    "apps.driving",
    "apps.garage",
    "apps.citizen",
    "apps.mobile",
    "apps.assistant",
    "apps.tags",
    "apps.homepage",
    "apps.ride",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.RequestIdMiddleware",
    "apps.core.middleware.NoStoreMiddleware",
    "apps.core.audit.AuditContextMiddleware",
    "apps.core.nid_guard.NidInQueryMiddleware",
    "apps.core.input_guard.NulByteGuardMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

AUTH_USER_MODEL = "iam.User"

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": env.str("POSTGRES_DB", default="dscc_erickshaw"),
        "USER": env.str("POSTGRES_USER", default="dscc"),
        "PASSWORD": env.str("POSTGRES_PASSWORD", default=""),
        "HOST": env.str("POSTGRES_HOST", default="db"),
        "PORT": env.str("POSTGRES_PORT", default="5432"),
        "CONN_MAX_AGE": 60,
    }
}

REDIS_URL = env.str("REDIS_URL", default="redis://redis:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}

# --- Celery ---
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TIMEZONE = "Asia/Dhaka"
CELERY_TASK_TRACK_STARTED = True
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BEAT_SCHEDULE = {
    "iam-sync-login-events": {"task": "iam.sync_login_events", "schedule": 60.0},
    "workflow-refresh-sla": {"task": "workflow.refresh_sla", "schedule": 3600.0},
    "ride-sweep-searches": {"task": "ride.sweep_searches", "schedule": 30.0},
    "ride-dispatch-bookings": {"task": "ride.dispatch_bookings", "schedule": 60.0},
    "ride-remind-riders": {"task": "ride.remind_riders", "schedule": 300.0},
    "ride-purge-routes": {"task": "ride.purge_routes", "schedule": crontab(hour=3, minute=50)},
    "notify-dispatch-due": {"task": "notify.dispatch_due", "schedule": 60.0},
    # X8.2: the queued text messages whose time has come (the retries of the real gateway)
    "notify-dispatch-due-sms": {"task": "notify.dispatch_due_sms", "schedule": 60.0},
    "fleet-expire-licences": {"task": "fleet.expire_licences", "schedule": 3600.0},  # W4.1
    # X16: a chassis switch whose new value starts today is announced to the officers
    "fleet-announce-chassis-switches": {
        "task": "fleet.announce_chassis_switches",
        "schedule": crontab(hour=0, minute=10),
    },
    "finance-poll-payments": {"task": "finance.poll_payments", "schedule": 300.0},  # P4.2
    # W6.1 inspection booking reminders
    "police-booking-reminders": {
        "task": "police.send_booking_reminders",
        "schedule": 900.0,
    },
    # P4.1 nightly compliance jobs (Asia/Dhaka)
    "compliance-generate-cycles": {
        "task": "compliance.generate_cycles",
        "schedule": crontab(hour=1, minute=0),
    },
    "compliance-update-cycle-status": {
        "task": "compliance.update_cycle_status",
        "schedule": crontab(hour=1, minute=30),
    },
    "compliance-expire-certificates": {
        "task": "compliance.expire_certificates",
        "schedule": crontab(hour=2, minute=30),
    },
    "compliance-fitness-renewal-reminders": {
        "task": "compliance.fitness_renewal_reminders",
        "schedule": crontab(hour=3, minute=0),
    },
    # 01:15 Asia/Dhaka: licences past their last day expire, then the reminders go (X3.1)
    "licensing-daily": {
        "task": "licensing.daily",
        "schedule": crontab(hour=1, minute=15),
    },
    "compliance-end-of-life": {
        "task": "compliance.end_of_life",
        "schedule": crontab(hour=2, minute=45),
    },
    # P5.1 KPI materialised view
    "reports-refresh-kpi-daily": {"task": "reports.refresh_kpi_daily", "schedule": 900.0},
    "reports-purge-expired-exports": {
        "task": "reports.purge_expired_exports",
        "schedule": 24 * 60 * 60.0,
    },
    # 07:00 Asia/Dhaka: the 30-working-day decision clock (W5.1)
    "workflow-decision-clock": {
        "task": "workflow.decision_clock",
        "schedule": crontab(hour=7, minute=0),
    },
    # 04:15 Asia/Dhaka: the mock SMS outbox is trimmed (development table)
    "notify-purge-sms-outbox": {
        "task": "notify.purge_sms_outbox",
        "schedule": crontab(hour=4, minute=15),
    },
    # 07:30 Asia/Dhaka: registration-fee deadline reminder and auto-cancel (W7.1)
    "workflow-registration-fee-deadlines": {
        "task": "workflow.registration_fee_deadlines",
        "schedule": crontab(hour=7, minute=30),
    },
    # every 15 minutes: a paid invoice whose payment stage did not move on is retried (W5 audit)
    "workflow-resume-stalled-payments": {
        "task": "workflow.resume_stalled_payments",
        "schedule": 900.0,
    },
    # 07:15 Asia/Dhaka: bought forms past their validity are cancelled (W5.2)
    "workflow-expire-forms": {
        "task": "workflow.expire_forms",
        "schedule": crontab(hour=7, minute=15),
    },
    # 08:00 Asia/Dhaka: unpaid traffic fines due soon or overdue (X4.1)
    "enforcement-fine-reminders": {
        "task": "enforcement.fine_reminders",
        "schedule": crontab(hour=8, minute=0),
    },
    # 03:30 Asia/Dhaka: every per-NID count goes to the national hub again (only while it is on)
    "person-hub-resync": {
        "task": "person.hub_resync",
        "schedule": crontab(hour=3, minute=30),
    },
    # 02:00 Asia/Dhaka (CELERY_TIMEZONE): flag owners above the per-NID limit (P3.5)
    "workflow-nid-limit-scan": {
        "task": "workflow.nid_limit_scan",
        "schedule": crontab(hour=2, minute=0),
    },
}

# --- i18n / time ---
LANGUAGE_CODE = "bn"
LANGUAGES = [("bn", "বাংলা"), ("en", "English")]
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True
LOCALE_PATHS = [BASE_DIR / "locale"]

# --- Static / storage (S3 = MinIO) ---
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
S3_ENDPOINT = env.str("S3_ENDPOINT", default="http://minio:9000")
S3_BUCKET = env.str("S3_BUCKET", default="dscc-er")
S3_ACCESS_KEY = env.str("S3_ACCESS_KEY", default="")
S3_SECRET_KEY = env.str("S3_SECRET_KEY", default="")
# The browser follows presigned download links, so they are signed for an endpoint it can reach
# (dev: MinIO published on the host); uploads use the internal S3_ENDPOINT.
S3_PUBLIC_ENDPOINT = env.str(
    "S3_PUBLIC_ENDPOINT",
    default=f"http://localhost:{env.str('MINIO_API_PORT', default='9002')}",
)
FILE_MAX_MB = env.int("FILE_MAX_MB", default=5)
FILE_URL_EXPIRES_SECONDS = 300

# --- Audit (ADR-014) ---
# Number of reverse proxies in front of Django: the client IP is the hop THAT MANY from the right of
# X-Forwarded-For (the part before it can be forged by the client).
# Geometries must lie inside this box: min_lon, min_lat, max_lon, max_lat (DATABASE.md §1)
GEO_DSCC_BBOX = tuple(
    float(v) for v in env.str("GEO_DSCC_BBOX", default="90.33,23.65,90.53,23.80").split(",")
)
# 1 = our own web server only; 2 = another proxy in front of it (X10.6, the VM)
TRUSTED_PROXY_COUNT = env.int("TRUSTED_PROXY_COUNT", default=1)
# True: a failed audit write raises (dev, tests). False (production default): log at ERROR, go on.
AUDIT_RAISE_ON_FAILURE = env.bool("AUDIT_RAISE_ON_FAILURE", default=DEBUG)
# Dev only: lets `purge_demo_data` delete demo data (also needs DEBUG). Never in production.
ALLOW_PURGE = env.bool("ALLOW_PURGE", default=False)
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": S3_BUCKET,
            "endpoint_url": S3_ENDPOINT,
            "access_key": S3_ACCESS_KEY,
            "secret_key": S3_SECRET_KEY,
            "default_acl": None,
            "querystring_auth": True,
            "file_overwrite": False,
            "addressing_style": "path",
        },
    },
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# --- Keycloak (token auth arrives in P0.4; health only checks reachability) ---
# Internal URL (JWKS and Admin API fetched from here) vs public URL (the token issuer, KC_HOSTNAME).
KEYCLOAK_URL = env.str("KEYCLOAK_URL", default="http://keycloak:8080")
KEYCLOAK_PUBLIC_URL = env.str(
    "KEYCLOAK_PUBLIC_URL",
    default=f"http://localhost:{env.str('KEYCLOAK_HOST_PORT', default='8081')}",
)
KEYCLOAK_REALM = env.str("KEYCLOAK_REALM", default="dscc")
KEYCLOAK_API_AUDIENCE = env.str("KEYCLOAK_API_AUDIENCE", default="dscc-api")
KEYCLOAK_OFFICER_CLIENT_ID = env.str("KEYCLOAK_OFFICER_CLIENT_ID", default="officer-portal")
# R2.2: same portal, long (police) sessions; and the future Flutter app (disabled in Keycloak)
KEYCLOAK_OFFICER_LONG_CLIENT_ID = env.str("KEYCLOAK_OFFICER_LONG_CLIENT_ID", default="officer-long")
KEYCLOAK_MOBILE_CLIENT_ID = env.str("KEYCLOAK_MOBILE_CLIENT_ID", default="officer-mobile")
KEYCLOAK_CITIZEN_MOBILE_CLIENT_ID = env.str(
    "KEYCLOAK_CITIZEN_MOBILE_CLIENT_ID", default="citizen-mobile"
)
# Development only (M0.3): extra token issuers, e.g. the laptop's Wi-Fi address while a phone is
# tested. Production settings refuse to start with any.
KEYCLOAK_EXTRA_ISSUERS = [
    u.strip().rstrip("/") for u in env.list("KEYCLOAK_EXTRA_ISSUERS", default=[]) if u.strip()
]
KEYCLOAK_CITIZEN_CLIENT_ID = env.str("KEYCLOAK_CITIZEN_CLIENT_ID", default="citizen-portal")
KEYCLOAK_FIELD_CLIENT_ID = env.str("KEYCLOAK_FIELD_CLIENT_ID", default="field-app")
KEYCLOAK_ADMIN_CLIENT_ID = env.str("KEYCLOAK_ADMIN_CLIENT_ID", default="backend-admin")
KEYCLOAK_ADMIN_CLIENT_SECRET = env.str("KEYCLOAK_ADMIN_CLIENT_SECRET", default="")
# DEV ONLY: create staff accounts on first valid token. Production must keep this False.
PUBLIC_BASE_URL = env.str(
    "PUBLIC_BASE_URL", default=f"http://localhost:{env.str('CITIZEN_PORT', default='8080')}"
)
# W2.2: which SMS provider sends (mock | bulksmsbd | cloudxino); the sender name is a setting
SMS_PROVIDER = env.str("SMS_PROVIDER", default="mock")
# days the mock provider keeps its outbox rows (a development table: nothing real is sent)
SMS_OUTBOX_RETENTION_DAYS = env.int("SMS_OUTBOX_RETENTION_DAYS", default=14)

# The real gateway, CloudXino (https://sms.cloudxino.com/docs, ADR-X121). The key and the secret are
# typed into the local .env by the human and are never written in the code, the docs or the logs.
SMS_API_URL = env.str("SMS_API_URL", default="") or "https://sms.cloudxino.com/api/v1/sms/send"
SMS_API_KEY = env.str("SMS_API_KEY", default="")
SMS_API_SECRET = env.str("SMS_API_SECRET", default="")
# an approved sender id of the account; empty: the account's default
SMS_SENDER_ID = env.str("SMS_SENDER_ID", default="")
SMS_TIMEOUT_SECONDS = env.int("SMS_TIMEOUT_SECONDS", default=10)
# the length of a message; a setting, so it can be raised later
SMS_MAX_CHARS = env.int("SMS_MAX_CHARS", default=60)
# LOCAL = 01XXXXXXXXX, E164 = 8801XXXXXXXXX (no plus)
SMS_PHONE_FORMAT = env.str("SMS_PHONE_FORMAT", default="LOCAL").upper()
# the text put at the start of every message; unset: the city code (CITY_CODE); empty: none
SMS_SENDER_PREFIX = env.str("SMS_SENDER_PREFIX", default=None)
# how many times a failed message is tried again
SMS_RETRY_MAX = env.int("SMS_RETRY_MAX", default=3)
# who is told when the gateway refuses our messages (a wrong key, or no credit left)
SMS_LOW_CREDIT_ALERT_EMAIL = env.str("SMS_LOW_CREDIT_ALERT_EMAIL", default="")
# X10.7, for a live test: when set (mobile numbers, comma separated), a real gateway texts only
# these, so no other number in the database is reached. Empty: everyone.
SMS_ONLY_TO = env.str("SMS_ONLY_TO", default="")
# X8.2: the set-password link needs room for its URL; a cut URL is a broken link, so this one
# message may be longer than the ordinary limit
SMS_LINK_MAX_CHARS = env.int("SMS_LINK_MAX_CHARS", default=300)

# W2.1 citizen one-time codes (docs/REVISION_W.md): 6 digits, 5 minutes, 5 tries, resend after 60 s,
# at most 5 codes an hour per contact and per address; the set-password link of a counter account
# lives 24 hours
# the account made for an applicant at the counter (needs Keycloak); off in tests
COUNTER_ACCOUNTS_ENABLED = env.bool("COUNTER_ACCOUNTS_ENABLED", default=True)
# the super administrator account (ADR-W-025): repaired after every migrate, cannot be disabled
SUPER_ADMIN_EMAIL = env.str("SUPER_ADMIN_EMAIL", default="").strip().lower() or "admin@dscc.local"
OTP_LENGTH = env.int("OTP_LENGTH", default=6)
# X8.2: the code lives ten minutes (the prompt's rule), not five
OTP_TTL_MINUTES = env.int("OTP_TTL_MINUTES", default=10)
OTP_TTL_SECONDS = OTP_TTL_MINUTES * 60
OTP_MAX_ATTEMPTS = env.int("OTP_MAX_ATTEMPTS", default=5)
OTP_RESEND_SECONDS = env.int("OTP_RESEND_SECONDS", default=60)
OTP_MAX_PER_HOUR = env.int("OTP_MAX_PER_HOUR", default=5)  # per contact (email or mobile)
# X8.2: codes sent by SMS to one phone in an hour
OTP_MAX_SMS_PER_PHONE_PER_HOUR = env.int("OTP_MAX_SMS_PER_PHONE_PER_HOUR", default=5)
# per client address; fixed here so production cannot loosen it. Only dev.py reads an override
OTP_MAX_PER_IP_PER_HOUR = OTP_MAX_PER_HOUR
# DSCC Ride (RD1.2): mobile operators put many phones behind one address, so the app's codes have
# their own count per address; the limits per telephone above stay the same
RIDE_OTP_MAX_PER_IP_PER_HOUR = 100
# Sign-up, one-time code and set-password routes: requests per client address per hour
# (``iam.throttles.SignupIPThrottle``). Only ``dev.py`` reads it from the environment.
SIGNUP_MAX_PER_IP_PER_HOUR = 60
SET_PASSWORD_LINK_HOURS = 24
# W1.3: the two portals have their own origins (two ports); empty = the same as PUBLIC_BASE_URL
CITIZEN_BASE_URL = env.str("CITIZEN_BASE_URL", default="")
OFFICER_BASE_URL = env.str("OFFICER_BASE_URL", default="")
KEYCLOAK_AUTOPROVISION_STAFF = env.bool("KEYCLOAK_AUTOPROVISION_STAFF", default=False)
KEYCLOAK_JWKS_CACHE_SECONDS = 600
# Password for `manage.py seed_dev_users` (only usable when DEBUG=True).
DEV_SEED_PASSWORD = env.str("DEV_SEED_PASSWORD", default="")
# X10.4: the demonstration data set (``seed_demo``). A production build refuses it unless
# ALLOW_DEMO_SEED is on; the demo logins take DEMO_STAFF_PASSWORD (never printed), which Keycloak
# asks to change at the first sign-in unless DEMO_KEEP_PASSWORDS is on.
ALLOW_DEMO_SEED = env.bool("ALLOW_DEMO_SEED", default=False)
DEMO_STAFF_PASSWORD = env.str("DEMO_STAFF_PASSWORD", default="")
DEMO_KEEP_PASSWORDS = env.bool("DEMO_KEEP_PASSWORDS", default=False)
DEMO_SHEET_DIR = env.str("DEMO_SHEET_DIR", default=str(BASE_DIR / "backups"))

# --- Personal data protection (ADR-007, P2.1) ---
# PII_ENCRYPTION_KEY: base64 of 32 random bytes (AES-256-GCM). PII_KEY_ID (1-255) names it
# inside every stored blob so keys can be rotated; PII_OLD_KEYS = "id:base64,id:base64" keeps
# old blobs readable.
PII_ENCRYPTION_KEY = env.str("PII_ENCRYPTION_KEY", default="")
PII_KEY_ID = env.int("PII_KEY_ID", default=1)
PII_OLD_KEYS = env.str("PII_OLD_KEYS", default="")
PII_HASH_PEPPER = env.str("PII_HASH_PEPPER", default="")
# off | manual | api (api uses the mock adapter until the real EC integration, P9.2)
NID_VERIFY_MODE = env.str("NID_VERIFY_MODE", default="manual")
NID_MOCK_DELAY_SECONDS = env.float("NID_MOCK_DELAY_SECONDS", default=0.3)
# R3.3: the "Verify NID" check. ``mock`` calls the separate mock NID portal (nidmock/, synthetic
# data only); ``off`` switches the check off. A real Election Commission adapter comes with P9.2.
NID_VERIFY_PROVIDER = env.str("NID_VERIFY_PROVIDER", default="mock")
NIDMOCK_URL = env.str("NIDMOCK_URL", default="http://nidmock:8000")
NIDMOCK_API_KEY = env.str("NIDMOCK_API_KEY", default="")  # a secret in any shared setup
NIDMOCK_TIMEOUT_SECONDS = env.float("NIDMOCK_TIMEOUT_SECONDS", default=5.0)

# --- Smart plates and chassis chips (X13.1, ADR-X111) ---
# RD1.1: DSCC's own OSRM server (compose profile ``ride``); empty = distances are estimated
OSRM_URL = env.str("OSRM_URL", default="")
# RD1.2 (ADR-RD-01): the app's own tokens. The key signs nothing else; without one, development
# uses a key made from DJANGO_SECRET_KEY and production refuses to start (prod.py).
RIDE_AUTHENTICATION_CLASS = "apps.ride.authentication.RideTokenAuthentication"
RIDE_JWT_SIGNING_KEY = env.str("RIDE_JWT_SIGNING_KEY", default="")
RIDE_JWT_KEY_IS_SET = bool(RIDE_JWT_SIGNING_KEY)
if not RIDE_JWT_KEY_IS_SET:
    RIDE_JWT_SIGNING_KEY = hashlib.sha256(f"ride:{SECRET_KEY}".encode()).hexdigest()
# RD1.3: live positions and sockets (Redis), and the optional push (Firebase, ADR-RD-03)
RIDE_LIVE_PREFIX = "live"  # the tests use another place
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            # Channels waits up to 5 s for a message, and the Redis client stops reading after 5 s
            # by itself: without a longer limit quiet sockets were dropped at random
            "hosts": [{"address": REDIS_URL, "socket_timeout": 30}],
            "prefix": "ride-ws",
            "expiry": 30,
            "capacity": 200,
        },
    }
}
FCM_ENABLED = env.bool("FCM_ENABLED", default=False)
FCM_CREDENTIALS_FILE = env.str("FCM_CREDENTIALS_FILE", default="")
RIDE_ACCESS_TOKEN_SECONDS = env.int("RIDE_ACCESS_TOKEN_SECONDS", default=900)
RIDE_REFRESH_TOKEN_DAYS = env.int("RIDE_REFRESH_TOKEN_DAYS", default=60)
# wrong answers in one step of joining (licence, code, e-rickshaw), then how long it is closed
RIDE_STEP_TRIES = env.int("RIDE_STEP_TRIES", default=5)
RIDE_STEP_LOCK_SECONDS = env.int("RIDE_STEP_LOCK_SECONDS", default=3600)
# The master keys of the tags are never in the database or the repository: a secrets file the
# backend reads (docs/SECURITY.md, "Tag keys"). The simulator makes fake tags with fixed test keys
# and is for development and the demonstration only: production leaves it off (hard rule 18).
TAG_KEYS_FILE = env.str("TAG_KEYS_FILE", default="")
TAG_SIMULATOR_ENABLED = env.bool("TAG_SIMULATOR_ENABLED", default=False)

# --- National NID hub (X2.6, ADR-X29): per-NID counts shared between city corporations ---
# Only HMAC hashes of the NID (with NATIONAL_NID_PEPPER, the same in every city and different
# from PII_HASH_PEPPER), a kind and a count are exchanged; never a name. HUB_ENABLED=false uses
# the in-memory mock (nothing leaves the server). HUB_FAIL_MODE: ALLOW (go on, flag the
# application for the officer) or BLOCK (refuse while the hub cannot be reached).
NATIONAL_NID_PEPPER = env.str("NATIONAL_NID_PEPPER", default="")
HUB_ENABLED = env.bool("HUB_ENABLED", default=False)
HUB_URL = env.str("HUB_URL", default="http://nidmock:8000")
HUB_API_KEY = env.str("HUB_API_KEY", default="")  # a secret: this city's key at the hub
HUB_TIMEOUT_SECONDS = env.float("HUB_TIMEOUT_SECONDS", default=3.0)
HUB_FAIL_MODE = env.str("HUB_FAIL_MODE", default="ALLOW")
HUB_CACHE_SECONDS = env.int("HUB_CACHE_SECONDS", default=30)
# after a failed call, skip the hub for this long (one outage costs one timeout, not one per check)
HUB_DOWN_SECONDS = env.int("HUB_DOWN_SECONDS", default=15)

# --- Notifications (P3.6) ---
# Gmail free accounts stop at ~500 mails a day: stay well under (docs/SECURITY.md §2).
EMAIL_MAX_PER_MINUTE = env.int("EMAIL_MAX_PER_MINUTE", default=20)
EMAIL_MAX_PER_DAY = env.int("EMAIL_MAX_PER_DAY", default=400)

# --- Email (ADR-013) ---
# Named here (not only inside email_settings) so code and the type checker can read it.
EMAIL_MODE = env.str("EMAIL_MODE", default="mailpit")
globals().update(email_settings(env))

# --- DRF ---
# API throttles (X1.1, ADR-X16): technical limits, not regulated values
API_RATE_USER = env.str("API_RATE_USER", default="600/min")
API_RATE_ANON = env.str("API_RATE_ANON", default="60/min")
# X10.8: the public homepage and its pictures are cached reads that one page view hits ~15 times,
# and a mobile carrier puts many visitors behind one address: they get a larger allowance.
API_RATE_HOMEPAGE = env.str("API_RATE_HOMEPAGE", default="600/min")
API_RATE_RIDE_FARE = env.str("API_RATE_RIDE_FARE", default="20/min")  # RD1.1: the fare box
API_RATE_RIDE_SIGN_IN = env.str("API_RATE_RIDE_SIGN_IN", default="30/min")  # RD1.2, per address
API_RATE_RIDE_REFRESH = env.str("API_RATE_RIDE_REFRESH", default="60/min")
CITIZEN_STEP_RATE = env.str("CITIZEN_STEP_RATE", default="60/min")
# steps that send a driver's NID (the neutral refusal still answers yes or no)
CITIZEN_NID_TRY_RATE = env.str("CITIZEN_NID_TRY_RATE", default="20/hour")
# X2.2: a citizen's chassis number + sale code check, per user and per IP address
CHASSIS_LOOKUP_RATE = env.str("CHASSIS_LOOKUP_RATE", default="10/min")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.iam.authentication.KeycloakJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    # X1.1: every API call is throttled per user / per address; rates from the environment
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "user": API_RATE_USER,
        "anon": API_RATE_ANON,
        "homepage_read": API_RATE_HOMEPAGE,
        "payment_callback": "120/min",
        "public_receipt": "60/min",
        "ride_public_fare": API_RATE_RIDE_FARE,
        "ride_sign_in": API_RATE_RIDE_SIGN_IN,
        "ride_refresh": API_RATE_RIDE_REFRESH,
    },  # P4.2 public payment endpoints
    "NUM_PROXIES": TRUSTED_PROXY_COUNT,  # the proxies in front of the API
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "E-Rickshaw Management API",
    "DESCRIPTION": "E-rickshaw registration and monitoring for a city corporation.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    # two enums on a field called "status" with different choices would get a hash name
    "ENUM_NAME_OVERRIDES": {
        "ChassisStatusEnum": "apps.fleet.enums.ChassisStatus",
        "LicenceKindEnum": "apps.licensing.enums.LicenceKind",
        "LicenceStatusEnum": "apps.licensing.enums.LicenceStatus",
        "AppointmentPurposeEnum": "apps.licensing.enums.AppointmentPurpose",
        "AppointmentStatusEnum": "apps.licensing.enums.AppointmentStatus",
        "ChecklistKindEnum": "apps.licensing.enums.ChecklistKind",
        "ChecklistItemTypeEnum": "apps.licensing.enums.ChecklistItemType",
        "ChecklistRunStatusEnum": "apps.licensing.enums.ChecklistRunStatus",
        "ChecklistResultEnum": "apps.licensing.enums.ChecklistResult",
        "ChassisApprovalEnum": "apps.fleet.enums.ChassisApproval",
        "PortalBatchStatusEnum": "apps.fleet.enums.SubmissionStatus",
    },
}

# GDAL 3.6 (Debian bookworm) cannot block network access in spatial references (gis.W001). We only
# parse spatial data from trusted admins; revisit in P7.1 (hardening) or move to a newer base image.
SILENCED_SYSTEM_CHECKS = ["gis.W001"]

CORS_ALLOWED_ORIGINS: list[str] = []

# --- Misc ---
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
APP_VERSION = env.str("APP_VERSION", default="dev")
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Logging: JSON with request_id (apps.core.logging) ---
# how the form fee is paid until the payment gateways exist (P4.2): "mock" lets the Citizen Portal
# record a fake payment (development and tests only); anything else disables the mock endpoint
PAYMENT_MODE = env.str("PAYMENT_MODE", default="mock")

# TEMPORARY (ADR-X93): lets the System setting DEMO_ANY_INSPECTION_DATE take effect; off in prod.py
DEMO_DATES_POSSIBLE = True

# P4.2 real payment channels: off unless enabled AND credentials are set
# (docs/integrations/PAYMENTS.md).
# Credentials come from the environment only; nothing here has a real value.
PAYMENT_BKASH_ENABLED = env.bool("PAYMENT_BKASH_ENABLED", default=False)
PAYMENT_BKASH_BASE_URL = env.str("PAYMENT_BKASH_BASE_URL", default="")
PAYMENT_BKASH_APP_KEY = env.str("PAYMENT_BKASH_APP_KEY", default="")
PAYMENT_BKASH_APP_SECRET = env.str("PAYMENT_BKASH_APP_SECRET", default="")
PAYMENT_BKASH_USERNAME = env.str("PAYMENT_BKASH_USERNAME", default="")
PAYMENT_BKASH_PASSWORD = env.str("PAYMENT_BKASH_PASSWORD", default="")
PAYMENT_NAGAD_ENABLED = env.bool("PAYMENT_NAGAD_ENABLED", default=False)
PAYMENT_NAGAD_BASE_URL = env.str("PAYMENT_NAGAD_BASE_URL", default="")
PAYMENT_NAGAD_MERCHANT_ID = env.str("PAYMENT_NAGAD_MERCHANT_ID", default="")
PAYMENT_NAGAD_MERCHANT_PRIVATE_KEY = env.str("PAYMENT_NAGAD_MERCHANT_PRIVATE_KEY", default="")
PAYMENT_NAGAD_PG_PUBLIC_KEY = env.str("PAYMENT_NAGAD_PG_PUBLIC_KEY", default="")
PAYMENT_SSLCOMMERZ_ENABLED = env.bool("PAYMENT_SSLCOMMERZ_ENABLED", default=False)
PAYMENT_SSLCOMMERZ_BASE_URL = env.str("PAYMENT_SSLCOMMERZ_BASE_URL", default="")
PAYMENT_SSLCOMMERZ_STORE_ID = env.str("PAYMENT_SSLCOMMERZ_STORE_ID", default="")
PAYMENT_SSLCOMMERZ_STORE_PASSWORD = env.str("PAYMENT_SSLCOMMERZ_STORE_PASSWORD", default="")
PAYMENT_ROCKET_ENABLED = env.bool("PAYMENT_ROCKET_ENABLED", default=False)
PAYMENT_ROCKET_ROUTE = env.str("PAYMENT_ROCKET_ROUTE", default="sslcommerz")  # or "direct"
PAYMENT_ROCKET_BASE_URL = env.str("PAYMENT_ROCKET_BASE_URL", default="")
PAYMENT_ROCKET_KEY = env.str("PAYMENT_ROCKET_KEY", default="")
# optional callback IP allow-list as ``CHANNEL:ip`` pairs, comma separated (empty = any address)
PAYMENT_CALLBACK_ALLOWED_IPS = env.str("PAYMENT_CALLBACK_ALLOWED_IPS", default="")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_context": {"()": "apps.core.logging.RequestContextFilter"}},
    "formatters": {
        "json": {
            "()": "apps.core.logging.JsonFormatter",
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "filters": ["request_context"],
        }
    },
    "root": {"handlers": ["console"], "level": env.str("LOG_LEVEL", default="INFO")},
    # PDF libraries log every step and every font glyph at INFO: keep only their warnings
    "loggers": {
        "weasyprint": {"level": "WARNING"},
        "fontTools": {"level": "WARNING"},
    },
}
