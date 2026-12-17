"""Shared pytest fixtures for LocalStack governance verification."""

import os
from typing import Any

import boto3
from botocore.config import Config
import pytest

LOCALSTACK_ENDPOINT = os.environ.get("LOCALSTACK_ENDPOINT", "http://localhost:4566")
AWS_REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")


def make_client(service_name: str, region_name: str = AWS_REGION) -> Any:
    """Create a boto3 client configured to target the LocalStack endpoint."""
    return boto3.client(
        service_name,
        endpoint_url=LOCALSTACK_ENDPOINT,
        region_name=region_name,
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID", "test"),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY", "test"),
        config=Config(s3={"addressing_style": "path"}),
    )


@pytest.fixture(scope="session")
def org_client():
    """Return a LocalStack AWS Organizations boto3 client."""
    return make_client("organizations")


@pytest.fixture(scope="session")
def s3_client():
    """Return a LocalStack S3 boto3 client."""
    return make_client("s3")


@pytest.fixture(scope="session")
def cloudtrail_client():
    """Return a LocalStack CloudTrail boto3 client."""
    return make_client("cloudtrail")


@pytest.fixture(scope="session")
def budgets_client():
    """Return a LocalStack Budgets boto3 client."""
    return make_client("budgets")


@pytest.fixture(scope="session")
def sns_client():
    """Return a LocalStack SNS boto3 client."""
    return make_client("sns")


@pytest.fixture(scope="session")
def sqs_client():
    """Return a LocalStack SQS boto3 client."""
    return make_client("sqs")


@pytest.fixture(scope="session")
def config_client():
    """Return a LocalStack AWS Config boto3 client."""
    return make_client("config")


@pytest.fixture(scope="session")
def sts_client():
    """Return a LocalStack STS boto3 client."""
    return make_client("sts")
