"""Verification tests for Milestone 5: Financial Guardrails (AWS Budgets & SNS)."""

import json
import uuid

ACCOUNT_ID = "000000000000"
BUDGET_NAME = "enterprise-monthly-finops-guardrail"
SNS_TOPIC_NAME = "finops-budget-alerts"
SQS_QUEUE_NAME = "finops-budget-alerts-log"


def test_monthly_budget_and_threshold_notification(budgets_client, sns_client):
    """Verify $10 monthly COST budget and 80% ACTUAL threshold SNS notification."""
    budgets = budgets_client.describe_budgets(AccountId=ACCOUNT_ID)["Budgets"]
    by_name = {b["BudgetName"]: b for b in budgets}
    assert BUDGET_NAME in by_name

    budget = by_name[BUDGET_NAME]
    assert budget["BudgetType"] == "COST"
    assert float(budget["BudgetLimit"]["Amount"]) == 10.0
    assert budget["BudgetLimit"]["Unit"] == "USD"
    assert budget["TimeUnit"] == "MONTHLY"

    notifications = budgets_client.describe_notifications_for_budget(
        AccountId=ACCOUNT_ID, BudgetName=BUDGET_NAME
    )["Notifications"]
    assert len(notifications) >= 1

    notif = notifications[0]
    assert notif["ComparisonOperator"] == "GREATER_THAN"
    assert float(notif["Threshold"]) == 80.0
    assert notif["ThresholdType"] == "PERCENTAGE"
    assert notif["NotificationType"] == "ACTUAL"

    subscribers = budgets_client.describe_subscribers_for_notification(
        AccountId=ACCOUNT_ID, BudgetName=BUDGET_NAME, Notification=notif
    )["Subscribers"]
    sns_subs = [s for s in subscribers if s["SubscriptionType"] == "SNS"]
    assert len(sns_subs) == 1
    assert sns_subs[0]["Address"].endswith(f":{SNS_TOPIC_NAME}")

    topics = sns_client.list_topics()["Topics"]
    topic_arns = [t["TopicArn"] for t in topics]
    assert any(arn.endswith(f":{SNS_TOPIC_NAME}") for arn in topic_arns)


def test_budget_sns_topic_delivers_alert_to_sqs(sns_client, sqs_client):
    """Verify SNS topic subscriptions and deterministic alert delivery to SQS."""
    topic_arn = next(
        t["TopicArn"]
        for t in sns_client.list_topics()["Topics"]
        if t["TopicArn"].endswith(f":{SNS_TOPIC_NAME}")
    )
    subs = sns_client.list_subscriptions_by_topic(TopicArn=topic_arn)["Subscriptions"]
    protocols = {s["Protocol"] for s in subs}
    assert {"email", "sqs"}.issubset(protocols)

    queue_url = sqs_client.get_queue_url(QueueName=SQS_QUEUE_NAME)["QueueUrl"]
    marker = f"budget-alert-{uuid.uuid4().hex[:8]}"
    alert_payload = json.dumps(
        {
            "budgetName": BUDGET_NAME,
            "thresholdPercentage": 80,
            "actualSpendUSD": 8.25,
            "marker": marker,
        }
    )
    sns_client.publish(
        TopicArn=topic_arn,
        Subject="AWS Budget Threshold Alert (80%)",
        Message=alert_payload,
    )

    messages = sqs_client.receive_message(
        QueueUrl=queue_url, MaxNumberOfMessages=10, WaitTimeSeconds=2
    ).get("Messages", [])
    matched = [m for m in messages if marker in m["Body"]]
    assert len(matched) == 1, f"Expected alert message {marker} in SQS queue"
    for msg in matched:
        sqs_client.delete_message(QueueUrl=queue_url, ReceiptHandle=msg["ReceiptHandle"])
