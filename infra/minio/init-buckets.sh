#!/usr/bin/env bash
# Idempotent and strict: any failure fails the container (no swallowed errors).
# Creates the private app bucket and a bucket-limited app user.
set -euo pipefail

: "${MINIO_ROOT_USER:?}" "${MINIO_ROOT_PASSWORD:?}" "${S3_BUCKET:?}" "${S3_ACCESS_KEY:?}" "${S3_SECRET_KEY:?}"

mc alias set local http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null

mc mb --ignore-existing "local/${S3_BUCKET}"
mc anonymous set none "local/${S3_BUCKET}"

# Development and QA only: S3_TEST_BUCKET names a second bucket for the automated tests (X18 B-004).
# Unset (production), nothing extra is created or allowed.
TEST_BUCKET="${S3_TEST_BUCKET:-}"
TEST_ARNS=""
if [ -n "$TEST_BUCKET" ]; then
  mc mb --ignore-existing "local/${TEST_BUCKET}"
  mc anonymous set none "local/${TEST_BUCKET}"
  TEST_ARNS=", \"arn:aws:s3:::${TEST_BUCKET}\""
  TEST_OBJ=", \"arn:aws:s3:::${TEST_BUCKET}/*\""
fi
TEST_OBJ="${TEST_OBJ:-}"

cat > /tmp/policy.json <<POLICY
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["s3:ListBucket", "s3:GetBucketLocation"], "Resource": ["arn:aws:s3:::${S3_BUCKET}"${TEST_ARNS}]},
    {"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"], "Resource": ["arn:aws:s3:::${S3_BUCKET}/*"${TEST_OBJ}]}
  ]
}
POLICY

POLICY_NAME="${S3_BUCKET}-rw"
mc admin policy create local "$POLICY_NAME" /tmp/policy.json   # creates or updates
mc admin user add local "$S3_ACCESS_KEY" "$S3_SECRET_KEY"      # creates or updates the secret
# Attach only when missing (re-attaching an attached policy is an error).
if ! mc admin user info local "$S3_ACCESS_KEY" | grep -q "$POLICY_NAME"; then
  mc admin policy attach local "$POLICY_NAME" --user "$S3_ACCESS_KEY"
fi
mc admin user info local "$S3_ACCESS_KEY" | grep -q "$POLICY_NAME" \
  || { echo "minio-init: policy $POLICY_NAME is not attached to $S3_ACCESS_KEY" >&2; exit 1; }

echo "minio-init: bucket '${S3_BUCKET}' ready (private), user '${S3_ACCESS_KEY}' limited to it."
