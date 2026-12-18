# Enterprise Governance & AWS Landing Zone

Terraform-based AWS Landing Zone and multi-account governance platform running locally against an integrated LocalStack + Moto emulator gateway on port `4566`.

![Enterprise Governance & Landing Zone Demo](docs/assets/demo.gif)

## Architecture

The landing zone separates governance, security auditing, shared services, and application workloads across dedicated organizational units and accounts, guarded by Service Control Policies (SCPs), centralized KMS-encrypted CloudTrail auditing, AWS Budgets FinOps alerts, and AWS Config compliance monitoring.

```mermaid
flowchart TD
    Root["AWS Organization Root"]

    subgraph Mgmt["Management Account (environments/management)"]
        Org["AWS Organizations"]
        SCP["SCPs: DenyOutsideAllowedRegions & RequireProjectNameTag"]
        Budget["AWS Budget: $10/month (80% threshold)"]
        SNS["SNS Topic: finops-budget-alerts (KMS CMK)"]
        SQS["SQS Log Queue: finops-budget-alerts-log"]
        Budget --> SNS --> SQS
    end

    Root --> WorkloadsOU["Workloads OU (SCPs attached)"]
    Root --> SecurityOU["Security OU"]
    Root --> SharedOU["SharedServices OU"]

    SCP -.->|"Enforced on"| WorkloadsOU

    WorkloadsOU --> DevAcct["workloads-dev (Proj 1 Java Backend)"]
    WorkloadsOU --> TestAcct["workloads-test"]
    WorkloadsOU --> ProdAcct["workloads-prod"]
    SecurityOU --> SecAcct["security (Audit & Compliance Sink)"]
    SharedOU --> SharedAcct["shared-services"]

    subgraph SecEnv["Security Account (environments/security)"]
        Trail["Global CloudTrail (Multi-Region)"]
        AuditKMS["CloudTrail KMS CMK"]
        AuditS3["Encrypted Audit S3 Bucket"]
        ConfigRec["AWS Config Recorder & Rule"]
        ConfigS3["Encrypted Config Snapshots Bucket"]
        Trail -->|"SSE-KMS"| AuditS3
        AuditKMS -.-> AuditS3
        ConfigRec --> ConfigS3
    end

    subgraph DevEnv["Workloads/Dev Fixture (environments/workloads-dev)"]
        DevS3["proj1-java-backend-artifacts (SSE-KMS, Private)"]
    end

    ConfigRec -.->|"Evaluates S3_BUCKET_PUBLIC_READ_PROHIBITED"| DevS3
    ConfigRec -.->|"Evaluates S3_BUCKET_PUBLIC_READ_PROHIBITED"| AuditS3
```

## Governance & Audit Lifecycle

```mermaid
sequenceDiagram
    actor Engineer
    participant Gateway as Governance Gateway (:4566)
    participant SCP as Organizations SCP Engine
    participant Service as LocalStack / Moto AWS API
    participant Trail as Global CloudTrail
    participant AuditS3 as Security Audit S3 (SSE-KMS)
    participant Config as AWS Config Rule

    Engineer->>Gateway: API Request (e.g., S3 CreateBucket / PutPublicAccessBlock)
    Gateway->>SCP: Evaluate Region (us-east-1, eu-central-1) & ProjectName Tag
    alt Policy Violation
        SCP-->>Engineer: Explicit Deny
    else Allowed
        Gateway->>Service: Forward mutating API call
        Service-->>Gateway: 2xx Success
        Gateway->>Trail: Emit management event record
        Trail->>AuditS3: Deliver gzipped JSON log (SSE-KMS)
        Gateway-->>Engineer: 2xx Response
    end

    Engineer->>Config: StartConfigRulesEvaluation (s3-bucket-public-read-prohibited)
    Config->>Service: Inspect S3 PublicAccessBlock, ACL, and Bucket Policy
    Config-->>Engineer: EvaluationResults (COMPLIANT / NON_COMPLIANT)
```

## Repository Layout

```text
project/
├── docker-compose.yml                  # LocalStack 3.8 + Moto 5.0 + Governance Gateway
├── Makefile                            # up, down, fmt, validate, plan, apply, test, lint, clean
├── gateway/
│   └── server.py                       # Unified AWS :4566 router & CloudTrail/Config bridge
├── terraform/
│   ├── environments/
│   │   ├── management/                 # Organization, OUs, accounts, SCPs, Budgets, SNS/SQS
│   │   ├── security/                   # KMS CMKs, Audit S3 bucket, CloudTrail, AWS Config
│   │   └── workloads-dev/              # Simulated Workloads/Dev S3 bucket (Proj 1 fixture)
│   └── modules/
│       ├── organization/               # aws_organizations_organization, OUs, member accounts
│       ├── scp/                        # DenyOutsideAllowedRegions & RequireProjectNameTag
│       ├── cloudtrail/                 # KMS CMK, hardened S3 log bucket, global CloudTrail
│       ├── budgets/                    # $10 monthly COST budget, KMS CMK, SNS & SQS alerting
│       └── config/                     # Config IAM role, delivery bucket, recorder, S3 rule
├── tests/                              # End-to-end boto3 pytest suite
└── docs/
    ├── vhs/demo.tape                   # Reproducible VHS terminal recording script
    └── assets/demo.gif                 # Rendered terminal demo
```

## Module Contracts

### `modules/organization`

| Type | Name | Description | Default |
| :--- | :--- | :--- | :--- |
| Input | `organization_name` | Descriptive prefix for organization naming | `enterprise-landing-zone` |
| Input | `account_email_domain` | Domain used for member account emails | `landingzone.internal` |
| Input | `enabled_policy_types` | Enabled organization policy types | `["SERVICE_CONTROL_POLICY", "TAG_POLICY"]` |
| Output | `organization_id` | AWS Organization ID | — |
| Output | `root_id` | Organization root ID | — |
| Output | `workloads_ou_id` | `Workloads` OU ID | — |
| Output | `security_ou_id` | `Security` OU ID | — |
| Output | `shared_services_ou_id` | `SharedServices` OU ID | — |
| Output | `account_ids` | Map of account names (`workloads-dev`, `workloads-test`, `workloads-prod`, `security`, `shared-services`) to IDs | — |

### `modules/scp`

| Type | Name | Description | Default |
| :--- | :--- | :--- | :--- |
| Input | `target_ou_id` | Target OU ID for SCP attachment | Required |
| Input | `allowed_regions` | Allowed AWS regions | `["us-east-1", "eu-central-1"]` |
| Input | `required_tag_key` | Mandatory tag key enforced at resource creation | `ProjectName` |
| Input | `exempt_global_actions` | Global control-plane actions exempted from region SCP | `["iam:*", "sts:*", "organizations:*", "budgets:*", "support:*", "cloudfront:*", "route53:*"]` |
| Input | `tagged_creation_actions` | Resource-creation actions requiring `required_tag_key` | `["ec2:RunInstances", "s3:CreateBucket", "rds:CreateDBInstance", "lambda:CreateFunction"]` |
| Output | `policy_ids` | Map of SCP logical keys to policy IDs | — |
| Output | `policy_arns` | Map of SCP logical keys to policy ARNs | — |
| Output | `attachment_ids` | Map of SCP attachment IDs | — |

### `modules/cloudtrail`

| Type | Name | Description | Default |
| :--- | :--- | :--- | :--- |
| Input | `trail_name` | Name of the multi-region CloudTrail trail | `enterprise-global-audit-trail` |
| Input | `bucket_name` | Centralized Security audit S3 bucket name | `enterprise-security-cloudtrail-logs-000000000000` |
| Input | `kms_alias_name` | KMS CMK alias for audit log encryption | `alias/enterprise-cloudtrail-logs` |
| Input | `s3_key_prefix` | S3 key prefix for delivered CloudTrail objects | `org-audit` |
| Output | `trail_name`, `trail_arn` | CloudTrail trail identifiers | — |
| Output | `audit_bucket_name`, `audit_bucket_arn` | Encrypted audit S3 bucket identifiers | — |
| Output | `kms_key_arn` | CloudTrail KMS CMK ARN | — |

### `modules/budgets`

| Type | Name | Description | Default |
| :--- | :--- | :--- | :--- |
| Input | `budget_name` | Monthly AWS Budget name | `enterprise-monthly-finops-guardrail` |
| Input | `limit_amount` | Monthly spend limit amount | `"10"` |
| Input | `limit_unit` | Currency unit | `"USD"` |
| Input | `time_unit` | Budget evaluation interval | `"MONTHLY"` |
| Input | `threshold_percentage` | Actual spend alert threshold (%) | `80` |
| Input | `sns_topic_name` | SNS topic name for budget notifications | `finops-budget-alerts` |
| Input | `sqs_queue_name` | SQS queue subscribed for deterministic verification | `finops-budget-alerts-log` |
| Input | `alert_email` | Email endpoint subscribed to alerts (empty to skip) | `finops-alerts@example.com` |
| Input | `project_name_filter` | Optional `ProjectName` `TagKeyValue` filter | `""` |
| Output | `budget_name`, `budget_arn` | AWS Budget identifiers | — |
| Output | `sns_topic_arn`, `sns_topic_name` | FinOps alert SNS topic identifiers | — |
| Output | `sqs_queue_url`, `sqs_queue_arn` | FinOps alert SQS queue identifiers | — |

### `modules/config`

| Type | Name | Description | Default |
| :--- | :--- | :--- | :--- |
| Input | `recorder_name` | AWS Config configuration recorder name | `enterprise-config-recorder` |
| Input | `delivery_channel_name` | AWS Config delivery channel name | `enterprise-config-delivery-channel` |
| Input | `delivery_bucket_name` | Config snapshot S3 delivery bucket name | `enterprise-security-config-snapshots-000000000000` |
| Input | `kms_alias_name` | KMS CMK alias for Config delivery encryption | `alias/enterprise-config-snapshots` |
| Input | `rule_name` | Managed Config rule name (`S3_BUCKET_PUBLIC_READ_PROHIBITED`) | `s3-bucket-public-read-prohibited` |
| Output | `recorder_name`, `delivery_channel_name`, `delivery_bucket_name` | AWS Config delivery and recording identifiers | — |
| Output | `config_role_arn` | IAM role ARN assumed by AWS Config | — |
| Output | `config_rule_name`, `config_rule_arn` | Compliance rule identifiers | — |

## Quickstart & Verification

> [!NOTE]
> LocalStack Community does not include `organizations`, `cloudtrail`, or `budgets`, nor active AWS Config rule evaluation. `docker-compose.yml` pairs LocalStack 3.8 (`s3`, `sns`, `sqs`, `sts`, `iam`, `kms`, `config`) with Moto 5.0 (`organizations`, `cloudtrail`, `budgets`) behind a unified Python gateway (`gateway/server.py`) on `http://localhost:4566` so all Terraform providers, AWS CLI commands, and `boto3` tests work identically without code changes.

1. Start the local AWS emulator stack:

   ```bash
   cd project
   make up
   ```

2. Format, validate, and security-scan all Terraform modules and environments:

   ```bash
   make lint
   ```

3. Apply all landing zone environments (`management`, `security`, `workloads-dev`):

   ```bash
   make apply
   ```

4. Run the full `pytest` integration verification suite:

   ```bash
   make test
   ```

5. Tear down containers and local Terraform state when finished:

   ```bash
   make down && make clean
   ```
