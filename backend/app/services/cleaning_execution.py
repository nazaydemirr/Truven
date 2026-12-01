"""Applies a reviewed cleaning plan as an immutable clean dataset version."""
from app.services.data_engine import assess_quality, clean_dataset, serialize_csv


def execute_cleaning_plan(dataset, plan: dict) -> dict:
    """Apply only known, reviewable operations; never mutate the raw dataset."""
    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), list):
        raise ValueError("Temizleme planı geçersiz.")
    allowed_fields = set(dataset.columns)
    allowed_actions = {"protect_pii", "normalize_date", "normalize_metric", "confirm_semantic_type"}
    for step in plan["steps"]:
        if not isinstance(step, dict) or step.get("field") not in allowed_fields or step.get("action") not in allowed_actions:
            raise ValueError("Temizleme planında izin verilmeyen alan veya işlem var.")
    assess_quality(dataset)
    cleaned = clean_dataset(dataset)
    return {
        "columns": cleaned.columns,
        "rows": cleaned.rows,
        "content": serialize_csv(cleaned.columns, cleaned.rows),
        "history": {
            "state": "COMPLETED",
            "raw_row_count": len(dataset.rows),
            "clean_row_count": len(cleaned.rows),
            "changes": cleaned.changes,
            "plan_steps": [{"field": step["field"], "action": step["action"], "approval_required": bool(step.get("approval_required"))} for step in plan["steps"]],
        },
    }
