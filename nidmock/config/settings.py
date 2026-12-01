"""Settings of the mock NID portal. Everything comes from the environment; the defaults are the
development ones (a throw-away key, synthetic data only)."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


SECRET_KEY = env("NIDMOCK_SECRET_KEY", "nidmock-dev-only-not-a-secret")
DEBUG = env("NIDMOCK_DEBUG", "true").lower() == "true"
ALLOWED_HOSTS = [h for h in env("NIDMOCK_ALLOWED_HOSTS", "*").split(",") if h]
CSRF_TRUSTED_ORIGINS = [
    o for o in env("NIDMOCK_CSRF_TRUSTED_ORIGINS", "").split(",") if o
]

# Nginx passes /nidmock/... through unchanged and the URLs below carry the prefix themselves
# (no script-name tricks: static files, the admin login and redirects all agree)
STATIC_URL = "/nidmock/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
USE_X_FORWARDED_HOST = True

# the key the main system sends in X-API-Key (a development placeholder; change it in .env)
API_KEY = env("NIDMOCK_API_KEY", "dev-key")
RATE_LIMIT_PER_MINUTE = int(env("NIDMOCK_RATE_LIMIT_PER_MINUTE", "120"))

# X2.6, the mock national hub: each city's key ("CODE:key,CODE:key"; only hashes are stored) and
# the national pepper, used here only by ``seed_hub`` to make demo counts for demo NIDs
HUB_RATE_LIMIT_PER_MINUTE = int(env("NIDMOCK_HUB_RATE_LIMIT_PER_MINUTE", "6000"))
HUB_CITY_KEYS = env("NIDMOCK_HUB_CITY_KEYS", "DSCC:dev-hub-dscc,DNCC:dev-hub-dncc,CCC:dev-hub-ccc")
NATIONAL_NID_PEPPER = env("NATIONAL_NID_PEPPER", "")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "records",
    "hub",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("NIDMOCK_DB_NAME", "nidmock"),
        "USER": env("NIDMOCK_DB_USER", "nidmock"),
        "PASSWORD": env("NIDMOCK_DB_PASSWORD", "nidmock-dev"),
        "HOST": env("NIDMOCK_DB_HOST", "db"),
        "PORT": env("NIDMOCK_DB_PORT", "5432"),
    }
}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en"
LOGIN_URL = "/nidmock/login/"
TIME_ZONE = "Asia/Dhaka"
USE_TZ = True
USE_I18N = True
