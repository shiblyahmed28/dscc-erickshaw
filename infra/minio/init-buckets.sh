#!/usr/bin/env bash
# Idempotent: creates the private app bucket and a bucket-limited app user.
set -euo pipefail

: "${MINIO_ROOT_USER:?}" "${MINIO_ROOT_PASSWORD:?}" "${S3_BUCKET:?}" "${S3_ACCESS_KEY:?}" "${S3_SECRET_KEY:?}"

mc alias set local http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null

mc mb --ignore-existing "local/${S3_BUCKET}"
mc anonymous set none "local/${S3_BUCKET}"

cat > /tmp/policy.json <<POLICY
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["s3:ListBucket", "s3:GetBucketLocation"], "Resource": ["arn:aws:s3:::${S3_BUCKET}"]},
    {"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"], "Resource": ["arn:aws:s3:::${S3_BUCKET}/*"]}
  ]
}
POLICY

POLICY_NAME="${S3_BUCKET}-rw"
mc admin policy create local "$POLICY_NAME" /tmp/policy.json 2>/dev/null \
  || mc admin policy create local "$POLICY_NAME" /tmp/policy.json
mc admin user add local "$S3_ACCESS_KEY" "$S3_SECRET_KEY" 2>/dev/null || true
mc admin policy attach local "$POLICY_NAME" --user "$S3_ACCESS_KEY" 2>/dev/null || true

echo "minio-init: bucket '${S3_BUCKET}' ready (private), user '${S3_ACCESS_KEY}' limited to it."
