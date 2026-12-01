from app.telemetry.events import ProductEventEmitter


def test_product_events_are_idempotent_and_correlated_to_workspace_and_actor():
    emitter = ProductEventEmitter()

    first = emitter.emit("evt_1", "import.completed", workspace_id="ws_1", actor_id="user_1", correlation_id="req_1")
    duplicate = emitter.emit("evt_1", "import.completed", workspace_id="ws_1", actor_id="user_1", correlation_id="req_1")

    assert first == duplicate
    assert len(emitter.events) == 1
    assert first["workspace_id"] == "ws_1"


def test_success_metrics_have_explicit_event_query_mapping():
    emitter = ProductEventEmitter()

    assert "first_verified_insight_minutes" in emitter.metric_queries
    assert "review_completion_rate" in emitter.metric_queries
    assert {"review.decided", "export.completed", "verifier.rejected"}.issubset(emitter.metric_queries["event_types"])
