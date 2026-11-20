# MinIO no longer publishes images or binaries (Docker Hub repo removed, dl.min.io returns 410,
# upstream repo archived). We compile the last tagged source releases ourselves. See ADR-001.
# Build: server RELEASE.2025-10-15T17-29-55Z, client (mc) RELEASE.2025-08-13T08-35-41Z.
ARG GO_IMAGE=golang:1.25-alpine
ARG MINIO_TAG=RELEASE.2025-10-15T17-29-55Z
ARG MC_TAG=RELEASE.2025-08-13T08-35-41Z

FROM ${GO_IMAGE} AS build
ARG MINIO_TAG
ARG MC_TAG
RUN apk add --no-cache git
RUN git clone --depth 1 --branch "${MINIO_TAG}" https://github.com/minio/minio /src/minio \
 && cd /src/minio && CGO_ENABLED=0 go build -trimpath -o /out/minio .
RUN git clone --depth 1 --branch "${MC_TAG}" https://github.com/minio/mc /src/mc \
 && cd /src/mc && CGO_ENABLED=0 go build -trimpath -o /out/mc .

FROM alpine:3.21
RUN apk add --no-cache ca-certificates bash \
 && adduser -D -u 1000 minio \
 && mkdir /data && chown minio /data
COPY --from=build /out/minio /usr/local/bin/minio
COPY --from=build /out/mc /usr/local/bin/mc
USER minio
EXPOSE 9000 9001
