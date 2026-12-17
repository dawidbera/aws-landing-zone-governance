"""Verification tests for Milestone 2: AWS Organizations hierarchy & accounts."""

EXPECTED_OUS = {"Workloads", "Security", "SharedServices"}

EXPECTED_ACCOUNTS_BY_OU = {
    "Workloads": {"workloads-dev", "workloads-test", "workloads-prod"},
    "Security": {"security"},
    "SharedServices": {"shared-services"},
}


def test_organization_exists_with_all_features(org_client):
    """Verify the AWS Organization exists with ALL feature set and policy types enabled."""
    org = org_client.describe_organization()["Organization"]
    assert org["FeatureSet"] == "ALL"

    roots = org_client.list_roots()["Roots"]
    assert len(roots) == 1
    enabled_types = {p["Type"] for p in roots[0]["PolicyTypes"] if p["Status"] == "ENABLED"}
    assert "SERVICE_CONTROL_POLICY" in enabled_types
    assert "TAG_POLICY" in enabled_types


def test_organizational_units_and_member_accounts(org_client):
    """Verify expected OUs under Root and member account placement inside each OU."""
    root_id = org_client.list_roots()["Roots"][0]["Id"]
    ous = org_client.list_organizational_units_for_parent(ParentId=root_id)["OrganizationalUnits"]
    ou_by_name = {ou["Name"]: ou["Id"] for ou in ous}

    assert EXPECTED_OUS.issubset(ou_by_name.keys())

    for ou_name, expected_accounts in EXPECTED_ACCOUNTS_BY_OU.items():
        children = org_client.list_accounts_for_parent(ParentId=ou_by_name[ou_name])["Accounts"]
        actual_names = {acct["Name"] for acct in children}
        assert expected_accounts.issubset(actual_names), (
            f"OU {ou_name} missing expected accounts: {expected_accounts - actual_names}"
        )

    all_accounts = org_client.list_accounts()["Accounts"]
    all_names = {acct["Name"] for acct in all_accounts}
    for expected_accounts in EXPECTED_ACCOUNTS_BY_OU.values():
        assert expected_accounts.issubset(all_names)
