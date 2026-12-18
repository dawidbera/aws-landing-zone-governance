Output project/docs/assets/demo.gif

Require aws
Require terraform
Require pytest

Set Shell "bash"
Set FontSize 14
Set Width 1200
Set Height 700
Set Padding 18
Set TypingSpeed 25ms

Env AWS_ACCESS_KEY_ID "test"
Env AWS_SECRET_ACCESS_KEY "test"
Env AWS_DEFAULT_REGION "us-east-1"
Env AWS_PAGER ""

Hide
Type "cd /home/d/repo/project"
Enter
Sleep 500ms
Type "clear"
Enter
Sleep 500ms
Show

Type "# 1. Verify Terraform formatting across all environments and modules"
Enter
Sleep 400ms
Type "terraform -chdir=terraform fmt -check -recursive"
Enter
Sleep 1500ms

Type "# 2. Inspect AWS Organizations accounts and Service Control Policies"
Enter
Sleep 400ms
Type "aws --endpoint-url=http://localhost:4566 organizations list-accounts --query 'Accounts[].{Name:Name,Id:Id,Status:Status}' --output table"
Enter
Sleep 2s
Type "aws --endpoint-url=http://localhost:4566 organizations list-policies --filter SERVICE_CONTROL_POLICY --query 'Policies[].{Name:Name,Id:Id}' --output table"
Enter
Sleep 2s

Type "# 3. Check global CloudTrail auditing status and $10 FinOps Budget"
Enter
Sleep 400ms
Type "aws --endpoint-url=http://localhost:4566 cloudtrail get-trail-status --name enterprise-global-audit-trail --query '{IsLogging:IsLogging,LatestDeliveryTime:LatestDeliveryTime}' --output table"
Enter
Sleep 2s
Type "aws --endpoint-url=http://localhost:4566 budgets describe-budgets --account-id 000000000000 --query 'Budgets[].{Name:BudgetName,Limit:BudgetLimit.Amount,Unit:BudgetLimit.Unit,Period:TimeUnit}' --output table"
Enter
Sleep 2s

Type "# 4. Verify AWS Config compliance for S3 buckets"
Enter
Sleep 400ms
Type "aws --endpoint-url=http://localhost:4566 configservice get-compliance-details-by-config-rule --config-rule-name s3-bucket-public-read-prohibited --query 'EvaluationResults[].{Bucket:EvaluationResultIdentifier.EvaluationResultQualifier.ResourceId,Compliance:ComplianceType}' --output table"
Enter
Sleep 2500ms

Type "# 5. Run end-to-end governance verification suite"
Enter
Sleep 400ms
Type "pytest -v tests/"
Enter
Sleep 5s
