"""Email settings from EMAIL_MODE (ADR-013): mailpit (default, dev) or gmail (real delivery)."""

from typing import Any

import environ


def email_settings(env: environ.Env) -> dict[str, Any]:
    mode = env.str("EMAIL_MODE", default="mailpit")
    common: dict[str, Any] = {
        "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "DEFAULT_FROM_EMAIL": env.str(
            "DEFAULT_FROM_EMAIL", default="DSCC E-Rickshaw <no-reply@example.com>"
        ),
        "EMAIL_TIMEOUT": 10,
    }
    if mode == "gmail":
        return {
            **common,
            "EMAIL_HOST": env.str("EMAIL_HOST", default="smtp.gmail.com"),
            "EMAIL_PORT": env.int("EMAIL_PORT", default=587),
            "EMAIL_USE_TLS": env.bool("EMAIL_USE_TLS", default=True),
            "EMAIL_HOST_USER": env.str("EMAIL_HOST_USER", default=""),
            "EMAIL_HOST_PASSWORD": env.str("EMAIL_HOST_PASSWORD", default=""),
        }
    return {
        **common,
        "EMAIL_HOST": env.str("MAILPIT_SMTP_HOST", default="mailpit"),
        "EMAIL_PORT": env.int("MAILPIT_SMTP_PORT", default=1025),
        "EMAIL_USE_TLS": False,
        "EMAIL_HOST_USER": "",
        "EMAIL_HOST_PASSWORD": "",
    }
