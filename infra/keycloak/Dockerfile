# Keycloak with the community email-OTP provider (ADR-013). Versions come from build args
# (.env: KEYCLOAK_VERSION, EMAIL_OTP_PROVIDER_VERSION); the provider version format is
# <plugin>-KC<keycloak>, so the Keycloak version MUST match the suffix of the provider build.
ARG KEYCLOAK_VERSION=26.8.2
ARG EMAIL_OTP_PROVIDER_VERSION=26.7.2-KC26.8.2

FROM curlimages/curl:8.11.1 AS provider
ARG EMAIL_OTP_PROVIDER_VERSION
ENV BASE=https://repo1.maven.org/maven2/io/github/mesutpiskin/keycloak-2fa-email-authenticator
WORKDIR /tmp
# Download the JAR and its .sha1 from Maven Central and fail the build when they do not match.
RUN set -eu; \
    JAR="keycloak-2fa-email-authenticator-${EMAIL_OTP_PROVIDER_VERSION}.jar"; \
    curl -fsSL -o "$JAR" "$BASE/${EMAIL_OTP_PROVIDER_VERSION}/$JAR"; \
    curl -fsSL -o "$JAR.sha1" "$BASE/${EMAIL_OTP_PROVIDER_VERSION}/$JAR.sha1"; \
    echo "$(cut -d' ' -f1 "$JAR.sha1")  $JAR" | sha1sum -c -; \
    mv "$JAR" provider.jar

FROM quay.io/keycloak/keycloak:${KEYCLOAK_VERSION}
COPY --from=provider --chown=keycloak:root /tmp/provider.jar /opt/keycloak/providers/email-otp-provider.jar
COPY --chown=keycloak:root themes/dscc /opt/keycloak/themes/dscc
