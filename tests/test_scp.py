"""Verification tests for Milestone 3: Service Control Policies (region & tagging)."""

import json


def _get_workloads_ou_id(org_client) -> str:
    root_id = org_client.list_roots()["Roots"][0]["Id"]
    ous = org_client.list_organizational_units_for_parent(ParentId=root_id)["OrganizationalUnits"]
    for ou in ous:
        if ou["Name"] == "Workloads":
            return ou["Id"]
    raise AssertionError("Workloads OU not found")


def test_region_and_tagging_scps_exist(org_client):
    """Verify both governance SCPs exist with expected Deny statements and conditions."""
    policies = org_client.list_policies(Filter="SERVICE_CONTROL_POLICY")["Policies"]
    by_name = {p["Name"]: p for p in policies}

    assert "DenyOutsideAllowedRegions" in by_name
    assert "RequireProjectNameTag" in by_name

    region_doc = json.loads(
        org_client.describe_policy(PolicyId=by_name["DenyOutsideAllowedRegions"]["Id"])["Policy"][
            "Content"
        ]
    )
    region_stmt = region_doc["Statement"][0]
    assert region_stmt["Effect"] == "Deny"
    assert set(region_stmt["Condition"]["StringNotEquals"]["aws:RequestedRegion"]) == {
        "us-east-1",
        "eu-central-1",
    }
    assert "iam:*" in region_stmt["NotAction"]
    assert "sts:*" in region_stmt["NotAction"]

    tag_doc = json.loads(
        org_client.describe_policy(PolicyId=by_name["RequireProjectNameTag"]["Id"])["Policy"][
            "Content"
        ]
    )
    tag_stmt = tag_doc["Statement"][0]
    assert tag_stmt["Effect"] == "Deny"
    assert tag_stmt["Condition"]["Null"]["aws:RequestTag/ProjectName"] == "true"
    assert "s3:CreateBucket" in tag_stmt["Action"]


def test_scps_attached_to_workloads_ou(org_client):
    """Verify both governance SCPs are attached to the Workloads OU."""
    workloads_ou_id = _get_workloads_ou_id(org_client)
    attached = org_client.list_policies_for_target(
        TargetId=workloads_ou_id, Filter="SERVICE_CONTROL_POLICY"
    )["Policies"]
    attached_names = {p["Name"] for p in attached}

    assert {"DenyOutsideAllowedRegions", "RequireProjectNameTag"}.issubset(attached_names)
