"""Project-scoped, approval-first planning for a master dataset.

The planner may suggest a dataset to use as the project's working table and
safe enrichments from other tables.  It deliberately does *not* join, edit or
persist data: that is a separate, user-approved operation.
"""
import json
from typing import Optional

from app.ai.contracts import ChatMessage, LLMCompletionRequest, LLMProvider, LLMProviderError
from app.services.connections import discover_connection
from app.services.data_engine import Dataset, serialize_csv
from app.services.data_understanding import safe_profile


_NON_TABULAR_SCHEMAS = {("page", "text"), ("image", "text", "confidence")}


def eligible_datasets(datasets: list[Dataset]) -> list[Dataset]:
    """Return only project tables that can safely participate in a join plan."""
    return [dataset for dataset in datasets if dataset.rows and tuple(dataset.columns) not in _NON_TABULAR_SCHEMAS]


def safe_dataset_catalog(datasets: list[Dataset]) -> list[dict]:
    """Create the only catalog that may be sent to an external model.

    Values and PII-risk fields are intentionally excluded.  The LLM can reason
    about a schema, but never needs customer contact details to suggest a plan.
    """
    return [
        {
            "id": dataset.id,
            "name": dataset.name,
            "row_count": len(dataset.rows),
            "fields": [
                {"name": field["name"], "observed_type": field["observed_type"], "missing_count": field["missing_count"]}
                for field in safe_profile(dataset)["fields"]
                if not field["pii_risk"]
            ],
        }
        for dataset in eligible_datasets(datasets)
    ]


class MasterDatasetPlanningService:
    def __init__(self, provider: Optional[LLMProvider] = None):
        self._provider = provider

    def plan(self, datasets: list[Dataset], objective: str = "") -> dict:
        catalog = safe_dataset_catalog(datasets)
        if not catalog:
            return {
                "state": "NO_ELIGIBLE_DATASETS",
                "master_dataset_id": None,
                "record_grain": None,
                "enrichments": [],
                "deferred_connections": [],
                "summary": "Önce CSV/Excel ya da doğrulanmış OCR/PDF tablosu ekleyin. Ham görsel ve belge kaynakları henüz birleştirme planına katılamaz.",
                "error_code": None,
            }
        eligible = eligible_datasets(datasets)
        fallback = _attach_confirmed_connections(_fallback_plan(eligible, catalog), eligible)
        if self._provider is None:
            return {**fallback, "state": "FALLBACK", "error_code": "LLM_NOT_CONFIGURED"}
        try:
            response = self._provider.complete(LLMCompletionRequest(messages=_prompt(catalog, objective), response_schema={"type": "object"}))
            plan = _attach_confirmed_connections(_validate(json.loads(response.content), catalog), eligible)
            return {**plan, "state": "COMPLETED", "error_code": None}
        except (LLMProviderError, ValueError, TypeError, json.JSONDecodeError):
            return {**fallback, "state": "FALLBACK", "error_code": "LLM_OUTPUT_REJECTED"}


def approved_master_dataset_name(source_name: str) -> str:
    return "{0} · ana veri (onaylandı)".format(source_name.strip() or "Ana tablo")


def materialize_master_dataset(plan: dict, datasets: list[Dataset]) -> dict:
    """Build a new master-table artifact only from a previously approved plan.

    Every proposed connection is measured again. A join that could multiply a
    record or lacks sufficient coverage is rejected rather than silently
    changing the analytical grain.
    """
    catalog = safe_dataset_catalog(datasets)
    validated = _validate(plan, catalog)
    eligible = {dataset.id: dataset for dataset in eligible_datasets(datasets)}
    master = eligible[validated["master_dataset_id"]]
    columns = list(master.columns)
    rows = [dict(row) for row in master.rows]
    lineage = []
    for enrichment in validated["enrichments"]:
        source = eligible[enrichment["dataset_id"]]
        connection = discover_connection(_safe_column_values(master), _safe_column_values(source))
        if connection["status"] != "AUTO_APPROVED" or connection.get("key") != enrichment["left_key"] or connection.get("right_key") != enrichment["right_key"]:
            raise ValueError("{0} kaynağı güvenli biçimde birleştirilemedi. Kapsam ve kayıt çoğalma riski yeniden inceleme gerektiriyor.".format(source.name))
        additions = enrichment["columns_to_add"]
        if any(column in columns for column in additions):
            raise ValueError("{0} kaynağındaki eklenecek alanlardan biri ana tabloda zaten var; açık bir sütun eşlemesi gerekir.".format(source.name))
        index = {row.get(enrichment["right_key"]): row for row in source.rows if row.get(enrichment["right_key"]) not in (None, "")}
        matched_rows = 0
        for row in rows:
            matched = index.get(row.get(enrichment["left_key"]))
            if matched is not None:
                matched_rows += 1
            for column in additions:
                row[column] = "" if matched is None else matched.get(column, "")
        columns.extend(additions)
        lineage.append({
            "dataset_id": source.id,
            "left_key": enrichment["left_key"],
            "right_key": enrichment["right_key"],
            "columns_added": additions,
            "matched_row_count": matched_rows,
            "master_row_count": len(rows),
            "connection": {key: connection[key] for key in ("coverage", "cardinality", "measures", "explanation")},
        })
    return {
        "name": approved_master_dataset_name(master.name),
        "columns": columns,
        "rows": rows,
        "content": serialize_csv(columns, rows),
        "lineage": {"master_dataset_id": master.id, "record_grain": validated["record_grain"], "enrichments": lineage},
    }


def _prompt(catalog: list[dict], objective: str) -> tuple[ChatMessage, ...]:
    schema = {
        "master_dataset_id": "must exactly match one supplied id",
        "record_grain": "short Turkish statement describing one row",
        "enrichments": [{
            "dataset_id": "a different supplied id",
            "left_key": "a non-PII master field",
            "right_key": "a non-PII source field",
            "columns_to_add": ["non-PII source field names only"],
            "reason": "short Turkish explanation",
        }],
        "summary": "short Turkish explanation for a beginner",
    }
    return (
        ChatMessage("system", "You are a data integration planning agent. Return JSON only. Use only supplied ids and fields. Never infer raw values, relationships, or facts. This is a recommendation only; do not claim data was merged."),
        ChatMessage("user", json.dumps({"objective": objective, "datasets": catalog, "required_schema": schema}, ensure_ascii=False)),
    )


def _fallback_plan(datasets: list[Dataset], catalog: list[dict]) -> dict:
    by_id = {dataset.id: dataset for dataset in datasets}
    catalog_by_id = {item["id"]: item for item in catalog}
    # A table with more measures is normally the most useful analytical base;
    # row count is only the deterministic tie-breaker.
    master_id = max(
        catalog,
        key=lambda item: (sum(field["observed_type"] == "metric" for field in item["fields"]), item["row_count"], item["id"]),
    )["id"]
    master = by_id[master_id]
    enrichments = []
    for source_id, source in by_id.items():
        if source_id == master_id:
            continue
        result = discover_connection(_safe_column_values(master), _safe_column_values(source))
        if result["status"] == "NO_CANDIDATE":
            continue
        source_fields = {field["name"] for field in catalog_by_id[source_id]["fields"]}
        columns_to_add = [column for column in source.columns if column in source_fields and column != result["right_key"]][:8]
        if not columns_to_add:
            continue
        enrichments.append({
            "dataset_id": source_id,
            "left_key": result["key"],
            "right_key": result["right_key"],
            "columns_to_add": columns_to_add,
            "reason": "{0} alanı üzerinden teknik eşleşme önerildi; uygulamadan önce kullanıcı onayı gerekir.".format(result["key"]),
            "connection": {key: result[key] for key in ("status", "coverage", "cardinality", "measures", "explanation")},
        })
    return {
        "master_dataset_id": master_id,
        "record_grain": "{0} tablosundaki her kayıt".format(master.name),
        "enrichments": enrichments,
        "summary": "{0}, proje için başlangıç tablosu olarak önerildi. Öneriler veri değiştirmez; uygulamadan önce gözden geçirip onaylamanız gerekir.".format(master.name),
    }


def _safe_column_values(dataset: Dataset) -> dict[str, list]:
    allowed = {field["name"] for field in safe_profile(dataset)["fields"] if not field["pii_risk"]}
    return {column: [row.get(column) for row in dataset.rows] for column in dataset.columns if column in allowed}


def _attach_confirmed_connections(plan: dict, datasets: list[Dataset]) -> dict:
    """Keep only join suggestions that are still safe against observed data.

    An LLM can propose a useful analysis direction, but cannot turn a weak or
    row-multiplying relationship into an executable master-table enrichment.
    """
    by_id = {dataset.id: dataset for dataset in datasets}
    master = by_id[plan["master_dataset_id"]]
    confirmed = []
    deferred = []
    for enrichment in plan["enrichments"]:
        source = by_id[enrichment["dataset_id"]]
        connection = discover_connection(_safe_column_values(master), _safe_column_values(source))
        keys_match = connection.get("key") == enrichment["left_key"] and connection.get("right_key") == enrichment["right_key"]
        if connection["status"] != "AUTO_APPROVED" or not keys_match:
            deferred.append(_deferred_connection(source, connection, keys_match))
            continue
        confirmed.append({
            **enrichment,
            "connection": {key: connection[key] for key in ("status", "coverage", "cardinality", "measures", "explanation")},
        })
    summary = plan["summary"]
    if deferred:
        deferred_names = ", ".join(item["source_name"] for item in deferred)
        summary = "{0} {1} için yeterli eşleşme kanıtı olmadığı için bu kaynak ana tabloya eklenmedi.".format(summary, deferred_names)
    return {**plan, "enrichments": confirmed, "deferred_connections": deferred, "summary": summary[:500]}


def _deferred_connection(source: Dataset, connection: dict, keys_match: bool) -> dict:
    """Describe an unsafe join as a short, actionable user-facing check.

    The wording is deliberately about the relationship between tables, not the
    inner algorithm.  It gives a beginner a concrete next check while keeping
    the source separate until the evidence is good enough.
    """
    if connection["status"] == "NO_CANDIDATE":
        reason = "İki tabloda aynı kaydı temsil ettiği görünen ortak bir kimlik alanı bulunamadı. Bu kaynağın hangi sütunla bağlanacağını kontrol edin."
    elif not keys_match:
        reason = "Önerilen eşleştirme alanları mevcut veride güvenilir biçimde doğrulanamadı. Aynı kayıt türünü temsil eden sütunları kontrol edin."
    elif connection["cardinality"] != "ONE_TO_ONE":
        reason = "Bir kaydın bu kaynakta birden fazla karşılığı görünüyor. Birleştirme yapılırsa satırlar çoğalabilir; önce tekrar eden kayıtları kontrol edin."
    elif connection["coverage"] < 85:
        reason = "Kayıtların yalnızca %{0} kadarı eşleşiyor. Eksik eşleşen kayıtların aynı kimlik biçimini kullanıp kullanmadığını kontrol edin.".format(connection["coverage"])
    elif not connection["measures"]["type"]["compatible"]:
        reason = "Eşleştirme alanlarının veri biçimleri farklı görünüyor. Örneğin bir alanda sayı, diğerinde metin olabilir; biçimleri doğrulayın."
    else:
        reason = "İki tablonun zaman ayrıntısı birbiriyle uyuşmuyor. Aynı dönemleri karşılaştırdığınızdan emin olun."
    return {
        "dataset_id": source.id,
        "source_name": source.name,
        "reason": reason,
        "connection": {key: connection[key] for key in ("status", "coverage", "cardinality", "explanation") if key in connection},
    }


def _validate(payload: dict, catalog: list[dict]) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Invalid plan")
    by_id = {item["id"]: item for item in catalog}
    master_id = payload.get("master_dataset_id")
    grain = payload.get("record_grain")
    summary = payload.get("summary")
    if master_id not in by_id or not isinstance(grain, str) or not 2 <= len(grain.strip()) <= 240 or not isinstance(summary, str) or not summary.strip():
        raise ValueError("Invalid master plan")
    master_fields = {field["name"] for field in by_id[master_id]["fields"]}
    enrichments = payload.get("enrichments", [])
    if not isinstance(enrichments, list) or len(enrichments) > len(catalog) - 1:
        raise ValueError("Invalid enrichments")
    validated = []
    seen_sources = set()
    for item in enrichments:
        if not isinstance(item, dict) or item.get("dataset_id") not in by_id or item["dataset_id"] == master_id or item["dataset_id"] in seen_sources:
            raise ValueError("Invalid enrichment source")
        source_fields = {field["name"] for field in by_id[item["dataset_id"]]["fields"]}
        columns = item.get("columns_to_add")
        if item.get("left_key") not in master_fields or item.get("right_key") not in source_fields or not isinstance(columns, list) or not columns or len(columns) > 20:
            raise ValueError("Invalid enrichment fields")
        if any(not isinstance(column, str) or column not in source_fields or column == item["right_key"] for column in columns):
            raise ValueError("Invalid enrichment columns")
        if not isinstance(item.get("reason"), str) or not item["reason"].strip():
            raise ValueError("Invalid enrichment reason")
        seen_sources.add(item["dataset_id"])
        validated.append({
            "dataset_id": item["dataset_id"], "left_key": item["left_key"], "right_key": item["right_key"],
            "columns_to_add": list(dict.fromkeys(columns)), "reason": item["reason"].strip()[:300],
        })
    return {"master_dataset_id": master_id, "record_grain": grain.strip(), "enrichments": validated, "summary": summary.strip()[:500]}
