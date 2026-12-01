from app.telemetry.logging import SafeStructuredLogger


def test_structured_log_keeps_correlation_chain_and_redacts_pii_and_secrets():
    logger = SafeStructuredLogger()

    entry = logger.record("tool.completed", correlation_id="req_1", job_id="job_1", run_id="run_1", email="person@example.com", api_key="hidden")

    assert entry["correlation_id"] == "req_1"
    assert entry["job_id"] == "job_1"
    assert entry["run_id"] == "run_1"
    assert entry["email"] == "[REDACTED]"
    assert entry["api_key"] == "[REDACTED]"


def test_operational_metrics_expose_queue_latency_and_error_signals():
    logger = SafeStructuredLogger()
    logger.record("job.failed", correlation_id="req_2", error_code="TOOL_TIMEOUT")

    assert logger.metrics == {"queue_depth": 0, "latency_ms": [], "errors": {"TOOL_TIMEOUT": 1}}
