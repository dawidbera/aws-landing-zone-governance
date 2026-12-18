"""Verification tests for Milestone 6: Compliance Monitoring (AWS Config)."""

import uuid

RULE_NAME = "s3-bucket-public-read-prohibited"
RECORDER_NAME = "enterprise-config-recorder"
WORKLOADS_DEV_BUCKET = "proj1-java-backend-artifacts-000000000000"


def test_config_recorder_and_rule_are_active(config_client):
    """Verify AWS Config recorder, delivery channel, and S3 public-read rule are active."""
    recorders = config_client.describe_configuration_recorders()["ConfigurationRecorders"]
    assert any(r["name"] == RECORDER_NAME for r in recorders)

    statuses = config_client.describe_configuration_recorder_status(
        ConfigurationRecorderNames=[RECORDER_NAME]
    )["ConfigurationRecordersStatus"]
    assert len(statuses) == 1
    assert statuses[0]["recording"] is True

    channels = config_client.describe_delivery_channels()["DeliveryChannels"]
    assert len(channels) >= 1

    rules = config_client.describe_config_rules(ConfigRuleNames=[RULE_NAME])["ConfigRules"]
    assert len(rules) == 1
    assert rules[0]["Source"]["SourceIdentifier"] == "S3_BUCKET_PUBLIC_READ_PROHIBITED"


def test_config_evaluates_compliant_and_non_compliant_s3_buckets(config_client, s3_client):
    """Evaluate compliant Workloads/Dev bucket vs temporary public-read S3 bucket."""
    non_compliant_bucket = f"config-noncompliant-{uuid.uuid4().hex[:8]}"
    s3_client.create_bucket(Bucket=non_compliant_bucket)
    try:
        s3_client.put_public_access_block(
            Bucket=non_compliant_bucket,
            PublicAccessBlockConfiguration={
                "BlockPublicAcls": False,
                "IgnorePublicAcls": False,
                "BlockPublicPolicy": False,
                "RestrictPublicBuckets": False,
            },
        )
        s3_client.put_bucket_acl(Bucket=non_compliant_bucket, ACL="public-read")

        config_client.start_config_rules_evaluation(ConfigRuleNames=[RULE_NAME])
        details = config_client.get_compliance_details_by_config_rule(
            ConfigRuleName=RULE_NAME
        )["EvaluationResults"]
        by_bucket = {
            item["EvaluationResultIdentifier"]["EvaluationResultQualifier"]["ResourceId"]: item[
                "ComplianceType"
            ]
            for item in details
        }

        assert by_bucket.get(WORKLOADS_DEV_BUCKET) == "COMPLIANT"
        assert by_bucket.get(non_compliant_bucket) == "NON_COMPLIANT"

        summary = config_client.describe_compliance_by_config_rule(
            ConfigRuleNames=[RULE_NAME]
        )["ComplianceByConfigRules"]
        assert summary[0]["Compliance"]["ComplianceType"] == "NON_COMPLIANT"
    finally:
        s3_client.delete_bucket(Bucket=non_compliant_bucket)

    config_client.start_config_rules_evaluation(ConfigRuleNames=[RULE_NAME])
    clean_summary = config_client.describe_compliance_by_config_rule(
        ConfigRuleNames=[RULE_NAME]
    )["ComplianceByConfigRules"]
    assert clean_summary[0]["Compliance"]["ComplianceType"] == "COMPLIANT"
