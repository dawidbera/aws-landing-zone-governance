"""Verification tests for Milestone 4: Global Auditing (Encrypted S3 & CloudTrail)."""

import gzip
import json
import uuid

AUDIT_BUCKET = "enterprise-security-cloudtrail-logs-000000000000"
TRAIL_NAME = "enterprise-global-audit-trail"


def test_cloudtrail_is_configured_and_logging(cloudtrail_client, s3_client):
    """Verify multi-region CloudTrail configuration and KMS-encrypted S3 bucket hardening."""
    trails = cloudtrail_client.describe_trails(trailNameList=[TRAIL_NAME])["trailList"]
    assert len(trails) == 1
    trail = trails[0]

    assert trail["Name"] == TRAIL_NAME
    assert trail["S3BucketName"] == AUDIT_BUCKET
    assert trail["IsMultiRegionTrail"] is True
    assert trail["IncludeGlobalServiceEvents"] is True
    assert trail["LogFileValidationEnabled"] is True
    assert trail.get("KmsKeyId")

    status = cloudtrail_client.get_trail_status(Name=TRAIL_NAME)
    assert status["IsLogging"] is True

    enc = s3_client.get_bucket_encryption(Bucket=AUDIT_BUCKET)
    rule = enc["ServerSideEncryptionConfiguration"]["Rules"][0]["ApplyServerSideEncryptionByDefault"]
    assert rule["SSEAlgorithm"] == "aws:kms"

    pab = s3_client.get_public_access_block(Bucket=AUDIT_BUCKET)["PublicAccessBlockConfiguration"]
    assert all(
        [
            pab["BlockPublicAcls"],
            pab["IgnorePublicAcls"],
            pab["BlockPublicPolicy"],
            pab["RestrictPublicBuckets"],
        ]
    )

    versioning = s3_client.get_bucket_versioning(Bucket=AUDIT_BUCKET)
    assert versioning["Status"] == "Enabled"


def test_cloudtrail_delivers_logs_to_s3_on_api_activity(s3_client):
    """Trigger sample AWS API activity and confirm CloudTrail log objects are written to S3."""
    probe_bucket = f"ct-probe-{uuid.uuid4().hex[:8]}"
    s3_client.create_bucket(Bucket=probe_bucket)
    try:
        listed = s3_client.list_objects_v2(
            Bucket=AUDIT_BUCKET, Prefix="org-audit/AWSLogs/"
        )
        objects = listed.get("Contents", [])
        assert len(objects) > 0, "Expected CloudTrail log objects in Security S3 bucket"

        latest_key = objects[-1]["Key"]
        assert latest_key.endswith(".json.gz")

        raw = s3_client.get_object(Bucket=AUDIT_BUCKET, Key=latest_key)["Body"].read()
        payload = json.loads(gzip.decompress(raw).decode("utf-8"))
        assert "Records" in payload and len(payload["Records"]) >= 1
        assert payload["Records"][0]["eventSource"].endswith(".amazonaws.com")
    finally:
        s3_client.delete_bucket(Bucket=probe_bucket)
