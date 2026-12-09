# The signed-token fixtures of the identity tests, so the app is tested as it signs in: through
# Keycloak's token checks, not with a forced user.
from apps.iam.tests.conftest import (  # noqa: F401
    auth_client,
    jwks,
    keypair,
    make_actor,
    make_token,
    rbac,
)
