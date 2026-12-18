"""Lightweight AWS governance emulator gateway routing LocalStack and Moto.

Routes AWS API requests on port 4566 between:
- LocalStack 3.8 (s3, sns, sqs, sts, iam, kms, config)
- Moto 5.0 (organizations, cloudtrail, budgets)

Bridges two cross-service emulator gaps cleanly without altering AWS clients:
1. Mirrors CloudTrail target S3 bucket existence into Moto and writes gzipped
   CloudTrail audit log objects to the configured LocalStack S3 bucket when
   logging is active.
2. Evaluates AWS Config rules (e.g. S3_BUCKET_PUBLIC_READ_PROHIBITED) against
   live LocalStack S3 buckets for StartConfigRulesEvaluation,
   GetComplianceDetailsByConfigRule, and DescribeComplianceByConfigRule.
"""

from __future__ import annotations

import datetime as dt
import gzip
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import threading
import urllib.parse
import uuid
import xml.etree.ElementTree as ET

LOCALSTACK_HOST = os.environ.get("LOCALSTACK_HOST", "localstack")
LOCALSTACK_PORT = int(os.environ.get("LOCALSTACK_PORT", "4566"))
MOTO_HOST = os.environ.get("MOTO_HOST", "moto")
MOTO_PORT = int(os.environ.get("MOTO_PORT", "5000"))
LISTEN_PORT = int(os.environ.get("GATEWAY_PORT", "4566"))
ACCOUNT_ID = os.environ.get("AWS_ACCOUNT_ID", "000000000000")

MOTO_SERVICES = {"organizations", "cloudtrail", "budgets"}
CRED_RE = re.compile(r"Credential=[^/]+/\d{8}/([^/]+)/([^/]+)/aws4_request")

TARGET_SERVICE_MAP = {
    "AWSOrganizationsV20161128": "organizations",
    "com.amazonaws.cloudtrail": "cloudtrail",
    "CloudTrail_20131101": "cloudtrail",
    "AWSBudgetServiceGateway": "budgets",
    "StarlingDoveService": "config",
}

STATE_LOCK = threading.Lock()
TRAILS: dict[str, dict] = {}
TRAILS_SYNCED = False
EVALUATIONS: dict[str, list[dict]] = {}
BUDGET_SUBSCRIBERS: dict[tuple, list[dict]] = {}
BUDGET_TAGS: dict[str, dict[str, str]] = {}


def _budget_notif_key(account_id: str, budget_name: str, notif: dict) -> tuple:
    """Build a normalized lookup key for budget notification subscribers."""
    return (
        account_id,
        budget_name,
        notif.get("NotificationType", ""),
        notif.get("ComparisonOperator", ""),
        float(notif.get("Threshold", 0)),
        notif.get("ThresholdType", ""),
    )


def detect_service_and_region(headers, path: str) -> tuple[str, str]:
    """Identify target AWS service and region from SigV4 or X-Amz-Target headers."""
    auth = headers.get("Authorization", "")
    match = CRED_RE.search(auth)
    if match:
        return match.group(2).lower(), match.group(1)

    target = headers.get("X-Amz-Target", "")
    for prefix, svc in TARGET_SERVICE_MAP.items():
        if prefix in target:
            return svc, "us-east-1"

    if path.startswith("/_localstack"):
        return "_localstack", "us-east-1"
    return "s3", "us-east-1"


def forward_http(
    host: str,
    port: int,
    method: str,
    path: str,
    headers: dict[str, str],
    body: bytes,
) -> tuple[int, list[tuple[str, str]], bytes]:
    """Forward an HTTP request and return (status, headers, body)."""
    conn = http.client.HTTPConnection(host, port, timeout=30)
    try:
        out_headers = {}
        for k, v in headers.items():
            kl = k.lower()
            if kl in {"connection", "keep-alive", "transfer-encoding", "proxy-connection", "host"}:
                continue
            out_headers[k] = v
        out_headers["Host"] = f"{host}:{port}"
        if body or method in {"POST", "PUT", "PATCH"}:
            out_headers["Content-Length"] = str(len(body))
        conn.request(method, path, body=body, headers=out_headers)
        resp = conn.getresponse()
        resp_body = resp.read()
        resp_headers = [
            (k, v)
            for k, v in resp.getheaders()
            if k.lower() not in {"transfer-encoding", "connection", "keep-alive"}
        ]
        return resp.status, resp_headers, resp_body
    finally:
        conn.close()


def ensure_moto_bucket(bucket_name: str) -> None:
    """Ensure Moto's internal S3 knows a bucket exists for CloudTrail trail creation."""
    if not bucket_name:
        return
    forward_http(
        MOTO_HOST,
        MOTO_PORT,
        "PUT",
        f"/{bucket_name}",
        {"Host": f"{MOTO_HOST}:{MOTO_PORT}"},
        b"",
    )


def _normalize_trail_name(name: str) -> str:
    """Extract plain trail name when Terraform passes a CloudTrail ARN."""
    if ":trail/" in name:
        return name.split(":trail/", 1)[1]
    return name


def _sync_trails_from_moto() -> None:
    """Populate TRAILS once from Moto if the gateway restarted after trail creation."""
    global TRAILS_SYNCED
    auth_header = "AWS4-HMAC-SHA256 Credential=test/20261217/us-east-1/cloudtrail/aws4_request"
    try:
        status, _, resp_body = forward_http(
            MOTO_HOST,
            MOTO_PORT,
            "POST",
            "/",
            {
                "Content-Type": "application/x-amz-json-1.1",
                "X-Amz-Target": "CloudTrail_20131101.DescribeTrails",
                "Authorization": auth_header,
            },
            b"{}",
        )
        with STATE_LOCK:
            TRAILS_SYNCED = True
        if status != 200 or not resp_body:
            return
        trails = json.loads(resp_body.decode("utf-8")).get("trailList", [])
        for trail in trails:
            t_name = trail.get("Name")
            if not t_name:
                continue
            st_status, _, st_body = forward_http(
                MOTO_HOST,
                MOTO_PORT,
                "POST",
                "/",
                {
                    "Content-Type": "application/x-amz-json-1.1",
                    "X-Amz-Target": "CloudTrail_20131101.GetTrailStatus",
                    "Authorization": auth_header,
                },
                json.dumps({"Name": t_name}).encode("utf-8"),
            )
            is_logging = False
            if st_status == 200 and st_body:
                is_logging = bool(json.loads(st_body.decode("utf-8")).get("IsLogging"))
            with STATE_LOCK:
                TRAILS.setdefault(
                    t_name,
                    {
                        "s3_bucket": trail.get("S3BucketName", ""),
                        "s3_key_prefix": trail.get("S3KeyPrefix", ""),
                        "kms_key_id": trail.get("KmsKeyId", ""),
                        "is_logging": is_logging,
                    },
                )
    except Exception:
        with STATE_LOCK:
            TRAILS_SYNCED = True


def deliver_cloudtrail_event(service: str, region: str, action: str, method: str, path: str) -> None:
    """Write a gzipped CloudTrail log file to LocalStack S3 for every active trail."""
    with STATE_LOCK:
        needs_sync = not TRAILS and not TRAILS_SYNCED
    if needs_sync:
        _sync_trails_from_moto()

    with STATE_LOCK:
        active_trails = [dict(t) for t in TRAILS.values() if t.get("is_logging") and t.get("s3_bucket")]

    if not active_trails:
        return

    now = dt.datetime.now(dt.timezone.utc)
    event_time = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    ts_compact = now.strftime("%Y%m%dT%H%MZ")
    event_id = str(uuid.uuid4())

    record = {
        "Records": [
            {
                "eventVersion": "1.09",
                "userIdentity": {
                    "type": "Root",
                    "principalId": ACCOUNT_ID,
                    "arn": f"arn:aws:iam::{ACCOUNT_ID}:root",
                    "accountId": ACCOUNT_ID,
                },
                "eventTime": event_time,
                "eventSource": f"{service}.amazonaws.com",
                "eventName": action,
                "awsRegion": region,
                "sourceIPAddress": "127.0.0.1",
                "userAgent": "aws-sdk-local-governance",
                "requestParameters": {"method": method, "path": path},
                "responseElements": None,
                "requestID": event_id,
                "eventID": event_id,
                "readOnly": method == "GET",
                "eventType": "AwsApiCall",
                "managementEvent": True,
                "recipientAccountId": ACCOUNT_ID,
            }
        ]
    }
    payload = gzip.compress(json.dumps(record).encode("utf-8"))

    for trail in active_trails:
        bucket = trail["s3_bucket"]
        prefix = trail.get("s3_key_prefix", "").strip("/")
        prefix_part = f"{prefix}/" if prefix else ""
        key = (
            f"{prefix_part}AWSLogs/{ACCOUNT_ID}/CloudTrail/{region}/"
            f"{now.strftime('%Y/%m/%d')}/"
            f"{ACCOUNT_ID}_CloudTrail_{region}_{ts_compact}_{event_id[:8]}.json.gz"
        )
        headers = {"Content-Type": "application/gzip"}
        kms_key = trail.get("kms_key_id")
        if kms_key:
            headers["x-amz-server-side-encryption"] = "aws:kms"
            headers["x-amz-server-side-encryption-aws-kms-key-id"] = kms_key
        forward_http(LOCALSTACK_HOST, LOCALSTACK_PORT, "PUT", f"/{bucket}/{key}", headers, payload)


def extract_action(service: str, headers, method: str, path: str, body: bytes) -> str:
    """Best-effort AWS API action name extraction for CloudTrail event logging."""
    target = headers.get("X-Amz-Target", "")
    if "." in target:
        return target.split(".")[-1]
    if body and b"Action=" in body:
        params = urllib.parse.parse_qs(body.decode("utf-8", errors="ignore"))
        if "Action" in params:
            return params["Action"][0]
    query = urllib.parse.parse_qs(urllib.parse.urlparse(path).query)
    if "Action" in query:
        return query["Action"][0]
    return f"{method}_{service}".upper()


def _s3_auth_headers() -> dict[str, str]:
    """Return synthetic SigV4 Authorization header so LocalStack routes to S3."""
    return {
        "Authorization": "AWS4-HMAC-SHA256 Credential=test/20261217/us-east-1/s3/aws4_request"
    }


def list_localstack_buckets() -> list[str]:
    """Return S3 bucket names currently present in LocalStack."""
    status, _, body = forward_http(
        LOCALSTACK_HOST, LOCALSTACK_PORT, "GET", "/", _s3_auth_headers(), b""
    )
    if status != 200 or not body:
        return []
    root = ET.fromstring(body)
    ns = ""
    if root.tag.startswith("{"):
        ns = root.tag.split("}")[0] + "}"
    return [el.text for el in root.findall(f".//{ns}Bucket/{ns}Name") if el.text]


def is_bucket_public_read(bucket: str) -> tuple[bool, str]:
    """Evaluate S3_BUCKET_PUBLIC_READ_PROHIBITED against LocalStack S3 bucket state."""
    s3_headers = _s3_auth_headers()
    pab_status, _, pab_body = forward_http(
        LOCALSTACK_HOST, LOCALSTACK_PORT, "GET", f"/{bucket}?publicAccessBlock", s3_headers, b""
    )
    ignore_public_acls = False
    restrict_public_buckets = False
    if pab_status == 200 and pab_body:
        root = ET.fromstring(pab_body)
        ns = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
        ignore_el = root.find(f".//{ns}IgnorePublicAcls")
        restrict_el = root.find(f".//{ns}RestrictPublicBuckets")
        ignore_public_acls = ignore_el is not None and (ignore_el.text or "").lower() == "true"
        restrict_public_buckets = (
            restrict_el is not None and (restrict_el.text or "").lower() == "true"
        )

    acl_status, _, acl_body = forward_http(
        LOCALSTACK_HOST, LOCALSTACK_PORT, "GET", f"/{bucket}?acl", s3_headers, b""
    )
    if acl_status == 200 and acl_body and not ignore_public_acls:
        root = ET.fromstring(acl_body)
        ns = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
        for grant in root.findall(f".//{ns}Grant"):
            uri_el = grant.find(f".//{ns}URI")
            perm_el = grant.find(f".//{ns}Permission")
            uri = uri_el.text if uri_el is not None and uri_el.text else ""
            perm = perm_el.text if perm_el is not None and perm_el.text else ""
            if (
                "AllUsers" in uri or "AuthenticatedUsers" in uri
            ) and perm in {"READ", "FULL_CONTROL"}:
                return True, f"Bucket ACL grants {perm} to {uri.rsplit('/', 1)[-1]}."

    pol_status, _, pol_body = forward_http(
        LOCALSTACK_HOST, LOCALSTACK_PORT, "GET", f"/{bucket}?policy", s3_headers, b""
    )
    if pol_status == 200 and pol_body and not restrict_public_buckets:
        try:
            policy = json.loads(pol_body.decode("utf-8"))
            for stmt in policy.get("Statement", []):
                if stmt.get("Effect") != "Allow":
                    continue
                principal = stmt.get("Principal")
                actions = stmt.get("Action", [])
                if isinstance(actions, str):
                    actions = [actions]
                is_wildcard_principal = principal == "*" or (
                    isinstance(principal, dict) and principal.get("AWS") == "*"
                )
                allows_read = any(
                    a in {"s3:*", "s3:GetObject", "s3:GetObject*", "*"} for a in actions
                )
                if is_wildcard_principal and allows_read and not stmt.get("Condition"):
                    return True, "Bucket policy grants unconditional public s3:GetObject."
        except json.JSONDecodeError:
            pass

    return False, "Bucket blocks public read access."


def evaluate_config_rule(rule_name: str) -> list[dict]:
    """Evaluate a Config rule against live LocalStack resources and cache results."""
    now_ts = dt.datetime.now(dt.timezone.utc).timestamp()
    results = []
    for bucket in list_localstack_buckets():
        non_compliant, reason = is_bucket_public_read(bucket)
        results.append(
            {
                "EvaluationResultIdentifier": {
                    "EvaluationResultQualifier": {
                        "ConfigRuleName": rule_name,
                        "ResourceType": "AWS::S3::Bucket",
                        "ResourceId": bucket,
                    },
                    "OrderingTimestamp": now_ts,
                },
                "ComplianceType": "NON_COMPLIANT" if non_compliant else "COMPLIANT",
                "ResultRecordedTime": now_ts,
                "ConfigRuleInvokedTime": now_ts,
                "Annotation": reason,
            }
        )
    with STATE_LOCK:
        EVALUATIONS[rule_name] = results
    return results


def describe_config_rules(headers: dict[str, str]) -> list[dict]:
    """Fetch registered AWS Config rules from LocalStack."""
    status, _, body = forward_http(
        LOCALSTACK_HOST,
        LOCALSTACK_PORT,
        "POST",
        "/",
        {
            "Content-Type": "application/x-amz-json-1.1",
            "X-Amz-Target": "StarlingDoveService.DescribeConfigRules",
            "Authorization": headers.get("Authorization", ""),
        },
        b"{}",
    )
    if status != 200 or not body:
        return []
    return json.loads(body.decode("utf-8")).get("ConfigRules", [])


class GatewayHandler(BaseHTTPRequestHandler):
    """HTTP handler dispatching AWS SDK / CLI requests to LocalStack or Moto."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        return

    def _read_body(self) -> bytes:
        transfer_enc = self.headers.get("Transfer-Encoding", "").lower()
        if "chunked" in transfer_enc:
            chunks = []
            while True:
                line = self.rfile.readline().strip()
                if not line:
                    break
                size = int(line.split(b";", 1)[0], 16)
                if size == 0:
                    self.rfile.readline()
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.readline()
            return b"".join(chunks)
        length = int(self.headers.get("Content-Length", "0") or "0")
        return self.rfile.read(length) if length > 0 else b""

    def _send_json(self, status: int, payload: dict, is_amz_json: bool = True) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header(
            "Content-Type",
            "application/x-amz-json-1.1" if is_amz_json else "application/json",
        )
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _handle_config_evaluation(self, action: str, req_headers: dict[str, str], body: bytes) -> bool:
        """Handle Config compliance evaluation APIs unsupported by LocalStack Community."""
        payload = json.loads(body.decode("utf-8")) if body else {}
        rules = {r["ConfigRuleName"]: r for r in describe_config_rules(req_headers)}

        if action == "StartConfigRulesEvaluation":
            rule_names = payload.get("ConfigRuleNames") or list(rules.keys())
            for name in rule_names:
                if name not in rules:
                    self._send_json(
                        400,
                        {
                            "__type": "NoSuchConfigRuleException",
                            "message": f"Config rule {name} does not exist.",
                        },
                    )
                    return True
                evaluate_config_rule(name)
            self._send_json(200, {})
            return True

        if action == "GetComplianceDetailsByConfigRule":
            rule_name = payload.get("ConfigRuleName", "")
            if rule_name not in rules:
                self._send_json(
                    400,
                    {
                        "__type": "NoSuchConfigRuleException",
                        "message": f"Config rule {rule_name} does not exist.",
                    },
                )
                return True
            results = evaluate_config_rule(rule_name)
            allowed = set(payload.get("ComplianceTypes") or [])
            if allowed:
                results = [r for r in results if r["ComplianceType"] in allowed]
            self._send_json(200, {"EvaluationResults": results})
            return True

        if action == "DescribeComplianceByConfigRule":
            rule_names = payload.get("ConfigRuleNames") or list(rules.keys())
            summaries = []
            for name in rule_names:
                if name not in rules:
                    continue
                results = evaluate_config_rule(name)
                non_compliant_count = sum(
                    1 for r in results if r["ComplianceType"] == "NON_COMPLIANT"
                )
                compliance_type = (
                    "NON_COMPLIANT"
                    if non_compliant_count > 0
                    else ("COMPLIANT" if results else "INSUFFICIENT_DATA")
                )
                summaries.append(
                    {
                        "ConfigRuleName": name,
                        "Compliance": {
                            "ComplianceType": compliance_type,
                            "ComplianceContributorCount": {
                                "CappedCount": non_compliant_count,
                                "CapExceeded": False,
                            },
                        },
                    }
                )
            self._send_json(200, {"ComplianceByConfigRules": summaries})
            return True

        return False

    def _handle_request(self) -> None:
        body = self._read_body()
        req_headers = dict(self.headers.items())
        service, region = detect_service_and_region(self.headers, self.path)
        action = extract_action(service, self.headers, self.command, self.path, body)

        if service == "_localstack" and self.path.startswith("/_localstack/health"):
            status, resp_headers, resp_body = forward_http(
                LOCALSTACK_HOST, LOCALSTACK_PORT, self.command, self.path, req_headers, body
            )
            if status == 200 and resp_body:
                try:
                    health = json.loads(resp_body.decode("utf-8"))
                    services = health.setdefault("services", {})
                    for svc in MOTO_SERVICES:
                        services[svc] = "available"
                    resp_body = json.dumps(health).encode("utf-8")
                    resp_headers = [
                        (k, str(len(resp_body)) if k.lower() == "content-length" else v)
                        for k, v in resp_headers
                    ]
                except json.JSONDecodeError:
                    pass
            self._write_response(status, resp_headers, resp_body)
            return

        if service == "config" and self._handle_config_evaluation(action, req_headers, body):
            return

        if service == "budgets" and self._handle_budgets_extensions(action, body):
            return

        if service == "cloudtrail" and body:
            try:
                ct_req = json.loads(body.decode("utf-8"))
                if action in {"CreateTrail", "UpdateTrail"}:
                    ensure_moto_bucket(ct_req.get("S3BucketName", ""))
                elif action in {"StartLogging", "StopLogging", "DeleteTrail"} and ct_req.get("Name"):
                    ct_req["Name"] = _normalize_trail_name(ct_req["Name"])
                    body = json.dumps(ct_req).encode("utf-8")
            except json.JSONDecodeError:
                pass

        target_host, target_port = (
            (MOTO_HOST, MOTO_PORT)
            if service in MOTO_SERVICES
            else (LOCALSTACK_HOST, LOCALSTACK_PORT)
        )

        status, resp_headers, resp_body = forward_http(
            target_host, target_port, self.command, self.path, req_headers, body
        )

        if service == "cloudtrail" and 200 <= status < 300:
            self._update_trail_state(action, body)
        elif service == "budgets" and 200 <= status < 300:
            self._update_budget_state(action, body)

        is_mutating = self.command in {"POST", "PUT", "DELETE", "PATCH"}
        is_read_query = action.startswith(("Describe", "List", "Get", "Lookup"))
        if is_mutating and not is_read_query and 200 <= status < 300:
            deliver_cloudtrail_event(service, region, action, self.command, self.path)

        self._write_response(status, resp_headers, resp_body)

    def _handle_budgets_extensions(self, action: str, body: bytes) -> bool:
        """Handle AWS Budgets endpoints unimplemented in Moto 5.0 (subscribers & tags)."""
        if action not in {
            "DescribeSubscribersForNotification",
            "ListTagsForResource",
            "TagResource",
            "UntagResource",
        }:
            return False
        payload = json.loads(body.decode("utf-8")) if body else {}
        if action == "DescribeSubscribersForNotification":
            key = _budget_notif_key(
                payload.get("AccountId", ACCOUNT_ID),
                payload.get("BudgetName", ""),
                payload.get("Notification", {}),
            )
            with STATE_LOCK:
                subs = list(BUDGET_SUBSCRIBERS.get(key, []))
            self._send_json(200, {"Subscribers": subs, "NextToken": None})
            return True
        if action == "ListTagsForResource":
            arn = payload.get("ResourceARN", "")
            with STATE_LOCK:
                tags = [{"Key": k, "Value": v} for k, v in BUDGET_TAGS.get(arn, {}).items()]
            self._send_json(200, {"ResourceTags": tags})
            return True
        if action == "TagResource":
            arn = payload.get("ResourceARN", "")
            with STATE_LOCK:
                tag_map = BUDGET_TAGS.setdefault(arn, {})
                for item in payload.get("ResourceTags", []):
                    tag_map[item["Key"]] = item["Value"]
            self._send_json(200, {})
            return True
        if action == "UntagResource":
            arn = payload.get("ResourceARN", "")
            with STATE_LOCK:
                tag_map = BUDGET_TAGS.get(arn, {})
                for key in payload.get("ResourceTagKeys", []):
                    tag_map.pop(key, None)
            self._send_json(200, {})
            return True
        return False

    def _update_budget_state(self, action: str, body: bytes) -> None:
        if not body:
            return
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            return
        account_id = payload.get("AccountId", ACCOUNT_ID)
        if action == "CreateBudget":
            budget_name = payload.get("Budget", {}).get("BudgetName", "")
            arn = f"arn:aws:budgets::{account_id}:budget/{budget_name}"
            with STATE_LOCK:
                for entry in payload.get("NotificationsWithSubscribers", []):
                    key = _budget_notif_key(account_id, budget_name, entry.get("Notification", {}))
                    BUDGET_SUBSCRIBERS[key] = list(entry.get("Subscribers", []))
                if "ResourceTags" in payload:
                    BUDGET_TAGS[arn] = {
                        item["Key"]: item["Value"] for item in payload.get("ResourceTags", [])
                    }
        elif action == "CreateNotification":
            budget_name = payload.get("BudgetName", "")
            key = _budget_notif_key(account_id, budget_name, payload.get("Notification", {}))
            with STATE_LOCK:
                BUDGET_SUBSCRIBERS[key] = list(payload.get("Subscribers", []))
        elif action == "DeleteNotification":
            budget_name = payload.get("BudgetName", "")
            key = _budget_notif_key(account_id, budget_name, payload.get("Notification", {}))
            with STATE_LOCK:
                BUDGET_SUBSCRIBERS.pop(key, None)
        elif action == "DeleteBudget":
            budget_name = payload.get("BudgetName", "")
            arn = f"arn:aws:budgets::{account_id}:budget/{budget_name}"
            with STATE_LOCK:
                for key in [k for k in BUDGET_SUBSCRIBERS if k[0] == account_id and k[1] == budget_name]:
                    BUDGET_SUBSCRIBERS.pop(key, None)
                BUDGET_TAGS.pop(arn, None)

    def _update_trail_state(self, action: str, body: bytes) -> None:
        if not body:
            return
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            return
        name = payload.get("Name")
        if not name:
            return
        name = _normalize_trail_name(name)
        with STATE_LOCK:
            if action in {"CreateTrail", "UpdateTrail"}:
                entry = TRAILS.setdefault(name, {"is_logging": False})
                if "S3BucketName" in payload:
                    entry["s3_bucket"] = payload["S3BucketName"]
                if "S3KeyPrefix" in payload:
                    entry["s3_key_prefix"] = payload["S3KeyPrefix"]
                if "KmsKeyId" in payload:
                    entry["kms_key_id"] = payload["KmsKeyId"]
            elif action == "StartLogging":
                TRAILS.setdefault(name, {})["is_logging"] = True
            elif action == "StopLogging":
                TRAILS.setdefault(name, {})["is_logging"] = False
            elif action == "DeleteTrail":
                TRAILS.pop(name, None)

    def _write_response(
        self, status: int, resp_headers: list[tuple[str, str]], resp_body: bytes
    ) -> None:
        self.send_response(status)
        has_cl = False
        for k, v in resp_headers:
            if k.lower() == "content-length":
                has_cl = True
            self.send_header(k, v)
        if not has_cl:
            self.send_header("Content-Length", str(len(resp_body)))
        self.end_headers()
        if resp_body and self.command != "HEAD":
            self.wfile.write(resp_body)

    def do_GET(self) -> None:
        self._handle_request()

    def do_POST(self) -> None:
        self._handle_request()

    def do_PUT(self) -> None:
        self._handle_request()

    def do_DELETE(self) -> None:
        self._handle_request()

    def do_HEAD(self) -> None:
        self._handle_request()

    def do_PATCH(self) -> None:
        self._handle_request()


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", LISTEN_PORT), GatewayHandler)
    print(f"Governance AWS gateway listening on 0.0.0.0:{LISTEN_PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
