"""X9.1: the sign-up address limit is a setting, not a number in the throttle class.

Production stays at 60 an hour per address; only the development settings read it from the
environment, so a second full e2e run inside the hour does not meet a 429."""

from django.test import override_settings

from apps.iam.throttles import SignupIPThrottle


def _limit() -> tuple[int | None, int | None]:
    throttle = SignupIPThrottle()
    return throttle.parse_rate(throttle.get_rate())


def test_the_default_is_sixty_an_hour():
    assert _limit() == (60, 3600)


@override_settings(SIGNUP_MAX_PER_IP_PER_HOUR=300)
def test_the_limit_follows_the_setting():
    assert _limit() == (300, 3600)
