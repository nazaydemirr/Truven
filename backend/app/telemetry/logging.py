class SafeStructuredLogger:
    """Structured log boundary that prevents PII/secrets from becoming observability data."""

    def __init__(self):
        self.entries = []
        self.metrics = {"queue_depth": 0, "latency_ms": [], "errors": {}}

    def record(self, event: str, **fields) -> dict:
        entry = {"event": event}
        for key, value in fields.items():
            entry[key] = "[REDACTED]" if key.lower() in {"email", "phone", "api_key", "token", "authorization", "secret"} else value
        if error_code := entry.get("error_code"):
            self.metrics["errors"][error_code] = self.metrics["errors"].get(error_code, 0) + 1
        self.entries.append(entry)
        return entry
