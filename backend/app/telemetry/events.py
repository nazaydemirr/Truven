class ProductEventEmitter:
    """In-memory idempotent event boundary; persistent analytics sink plugs in later."""

    metric_queries = {
        "first_verified_insight_minutes": "insight.verified minus import.completed by workspace",
        "review_completion_rate": "review.decided / review.created by workspace",
        "event_types": {"workspace.created", "import.completed", "review.decided", "export.completed", "insight.verified", "feedback.submitted", "verifier.rejected"},
    }

    def __init__(self):
        self._events = {}

    @property
    def events(self):
        return list(self._events.values())

    def emit(self, event_id: str, event_type: str, *, workspace_id: str, actor_id: str, correlation_id: str) -> dict:
        if event_type not in self.metric_queries["event_types"]:
            raise ValueError("Bilinmeyen ürün olayı.")
        return self._events.setdefault(event_id, {
            "id": event_id, "type": event_type, "workspace_id": workspace_id,
            "actor_id": actor_id, "correlation_id": correlation_id,
        })
