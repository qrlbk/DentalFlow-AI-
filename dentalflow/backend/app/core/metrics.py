from __future__ import annotations

from prometheus_client import Counter, Histogram

integration_inbound_total = Counter(
    "integration_inbound_total",
    "Inbound integration webhook events",
    ["provider", "tenant_id", "status"],
)

integration_outbound_total = Counter(
    "integration_outbound_total",
    "Outbound integration sends",
    ["provider", "tenant_id", "status"],
)

integration_webhook_auth_fail_total = Counter(
    "integration_webhook_auth_fail_total",
    "Failed webhook authentication",
    ["provider"],
)

integration_decrypt_fail_total = Counter(
    "integration_decrypt_fail_total",
    "Decryption failures for integration secrets",
    ["provider"],
)

external_api_fail_total = Counter(
    "external_api_fail_total",
    "External API failures by provider",
    ["provider"],
)

external_api_latency_seconds = Histogram(
    "external_api_latency_seconds",
    "External API latency by provider",
    ["provider"],
    buckets=(0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0),
)

