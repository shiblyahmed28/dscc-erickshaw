# MinIO no longer publishes images or binaries (Docker Hub repo removed, dl.min.io returns 410,
# upstream repo archived). We compile the last tagged source releases ourselves. See ADR-001.
# Reproducibility: base images pinned by digest; sources pinned by tag AND verified against a commit SHA.
ARG GO_IMAGE=golang:1.25-alpine@sha256:1ae0735f00daffa3aaf1363a5184c0d2dc55c78e3db4ec70241cdac97bf84b59
ARG RUNTIME_IMAGE=alpine@sha256:bc21487101ae47172509130ee1092cc273a831968d64b617776d1f69c81e42ab
ARG MINIO_TAG=RELEASE.2025-10-15T17-29-55Z
ARG MINIO_COMMIT=9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a
ARG MC_TAG=RELEASE.2025-08-13T08-35-41Z
ARG MC_COMMIT=7394ce0dd2a80935aded936b09fa12cbb3cb8096

FROM ${GO_IMAGE} AS build
ARG MINIO_TAG
ARG MINIO_COMMIT
ARG MC_TAG
ARG MC_COMMIT
RUN apk add --no-cache git
# BuildKit cache mounts keep Go modules/build cache between rebuilds (first build is ~17 min).
RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build \
    git clone --depth 1 --branch "${MINIO_TAG}" https://github.com/minio/minio /src/minio \
 && cd /src/minio \
 && test "$(git rev-parse HEAD)" = "${MINIO_COMMIT}" \
 && CGO_ENABLED=0 go build -trimpath -o /out/minio .
RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build \
    git clone --depth 1 --branch "${MC_TAG}" https://github.com/minio/mc /src/mc \
 && cd /src/mc \
 && test "$(git rev-parse HEAD)" = "${MC_COMMIT}" \
 && CGO_ENABLED=0 go build -trimpath -o /out/mc .

FROM ${RUNTIME_IMAGE}
RUN apk add --no-cache ca-certificates bash \
 && adduser -D -u 1000 minio \
 && mkdir /data && chown minio /data
COPY --from=build /out/minio /usr/local/bin/minio
COPY --from=build /out/mc /usr/local/bin/mc
USER minio
EXPOSE 9000 9001
