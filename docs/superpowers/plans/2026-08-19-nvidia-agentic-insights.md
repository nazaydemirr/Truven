# NVIDIA Agentic Insights Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** NVIDIA API Catalog ile çalışan, proje-scope'lu, kanıt-odaklı ve denetlenebilir AI içgörü açıklamaları üretmek; daha sonra aynı altyapı üzerinde Ask AI soru-cevap akışını açmak.

**Architecture:** Deterministik analiz motoru mevcut kanıt paketini üretmeye devam eder. Yeni Insight Agent yalnız bu maskelenmiş paketi NVIDIA'nın OpenAI-uyumlu endpoint'ine gönderir; backend yanıtı şema ve politika kapısından geçirip proje ve insight bağlamında kalıcılaştırır. UI yalnız seçili projenin doğrulanmış içgörüsüne ait AI açıklamasını gösterir.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy/PostgreSQL migrations, HTTPX, React/TypeScript/Vitest, Docker Compose, pytest.

**Spec:** `docs/superpowers/specs/2026-08-19-nvidia-agentic-insights-design.md`

## Global Constraints

- Ham dosya, satır seviyesi veri ve PII hiçbir dış LLM isteğine gönderilmez.
- LLM sayı hesaplamaz; her sayı yalnız Evidence Package allowlist'inden gelebilir.
- LLM serbest SQL, Python, shell veya ağ aracı çalıştıramaz.
- API anahtarı yalnız API/worker ortam değişkenidir; frontend, test fixture'ı, image ve loglarda yer almaz.
- AI yapılandırılmamışken mevcut deterministik işlevler çalışır; AI özelliği açıklanabilir biçimde `unavailable` döner.
- AI kayıtları workspace, company/project ve insight scope dışında okunamaz veya oluşturulamaz.
- Gerçek NVIDIA çağrısı yalnız kullanıcı anahtar ekledikten sonra, PII içermeyen düşük maliyetli smoke testte yapılır.

---

## File Structure

- Modify: `backend/app/config.py` — typed LLM environment contract.
- Modify: `.env.example`, `docker-compose.yml`, root dependency manifest — runtime secrets and HTTP client dependency.
- Create: `backend/app/ai/contracts.py` — provider-independent request/response/error dataclasses and protocol.
- Create: `backend/app/ai/nvidia.py` — NVIDIA API Catalog HTTP adapter; no storage or policy decisions.
- Create: `backend/app/ai/evidence.py` — allowlisted, PII-safe Evidence Package construction and hashing.
- Modify: `backend/app/ai/prompts.py`, `backend/app/ai/validator.py` — versioned Turkish prompt and structured output policy.
- Create: `backend/app/models/ai_explanations.py` and migration — project-scoped durable explanation records.
- Modify: `backend/app/main.py` — dependency construction and project/insight-scoped API routes.
- Create: `backend/app/services/ai_explanations.py` — Insight Agent orchestration service.
- Modify: `frontend/src/features/insights/insightApi.ts`, `frontend/src/features/insights/InsightWorkspace.tsx`, `frontend/src/features/insights/InsightWorkspace.test.tsx`, `frontend/src/styles.css` — AI explanation action, state and accessible result display.
- Create/modify: focused backend/frontend tests named below; update `README.md` with non-secret configuration instructions.

## Task 1: LLM Configuration and Provider Contract

**Files:**
- Modify: `backend/app/config.py`
- Modify: `.env.example`, `docker-compose.yml`, `requirements.txt`
- Create: `backend/app/ai/contracts.py`
- Test: `backend/tests/test_llm_config.py`, `backend/tests/test_nvidia_provider.py`

**Consumes:** Existing `Settings` and environment-backed secret pattern in `backend/app/providers.py`.

**Produces:** `LLMSettings`, `LLMProvider`, `LLMCompletionRequest`, `LLMCompletionResponse`, `LLMProviderError`, and `NvidiaLLMProvider` available to later tasks.

- [ ] **Step 1: Write failing configuration tests**

```python
def test_llm_is_disabled_without_key(monkeypatch):
    monkeypatch.delenv("TRUVEN_LLM_API_KEY", raising=False)
    settings = load_settings()
    assert settings.llm.enabled is False
    assert settings.llm.provider == "nvidia"

def test_llm_reads_nvidia_environment_contract(monkeypatch):
    monkeypatch.setenv("TRUVEN_LLM_API_KEY", "test-key")
    monkeypatch.setenv("TRUVEN_LLM_MODEL", "meta/llama-3.1-8b-instruct")
    settings = load_settings()
    assert settings.llm.enabled is True
    assert settings.llm.base_url == "https://integrate.api.nvidia.com/v1"
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest backend/tests/test_llm_config.py -v`

Expected: FAIL because `Settings` has no `llm` field.

- [ ] **Step 3: Implement typed configuration and provider protocol**

```python
@dataclass(frozen=True)
class LLMSettings:
    provider: str
    api_key: str | None
    base_url: str
    model: str | None
    timeout_seconds: float
    max_output_tokens: int

    @property
    def enabled(self) -> bool:
        return self.provider == "nvidia" and bool(self.api_key and self.model)
```

Add non-secret `.env.example` keys, pass only the LLM variables to API/worker Compose services, and add `httpx` to the backend dependency manifest. Define provider requests as structured chat messages and ensure provider logs/errors never include `api_key`.

- [ ] **Step 4: Write failing NVIDIA adapter tests**

```python
def test_nvidia_provider_posts_openai_compatible_request(respx):
    provider = NvidiaLLMProvider(LLMSettings(...))
    route = respx.post("https://integrate.api.nvidia.com/v1/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": '{"summary":"ok"}'}}]})
    )
    response = provider.complete(LLMCompletionRequest(messages=[...], response_schema=...))
    assert route.called
    assert response.content == '{"summary":"ok"}'
```

- [ ] **Step 5: Implement `NvidiaLLMProvider`**

Use `POST {base_url}/chat/completions`, `Authorization: Bearer <key>`, explicit timeout, model and `max_tokens`. Translate 401/403 to `LLM_CONFIGURATION_ERROR`, 429/5xx/timeout to `LLM_TEMPORARILY_UNAVAILABLE`, and malformed content to `LLM_INVALID_RESPONSE`.

- [ ] **Step 6: Run focused tests and commit**

Run: `pytest backend/tests/test_llm_config.py backend/tests/test_nvidia_provider.py -v`

Expected: PASS.

Commit:

```bash
git add backend/app/config.py backend/app/ai/contracts.py backend/app/ai/nvidia.py backend/tests/test_llm_config.py backend/tests/test_nvidia_provider.py .env.example docker-compose.yml requirements.txt
git commit -m "feat: add NVIDIA LLM configuration adapter"
```

## Task 2: Safe Evidence Package and Output Validation

**Files:**
- Create: `backend/app/ai/evidence.py`
- Modify: `backend/app/ai/prompts.py`, `backend/app/ai/validator.py`
- Test: `backend/tests/test_ai_evidence.py`, `backend/tests/test_ai_output_validator.py`

**Consumes:** Verified `ProjectInsight.result` and Task 1 LLM contracts.

**Produces:** `build_ai_evidence(insight) -> AIEvidencePackage`, `build_insight_explanation_prompt(package) -> list[ChatMessage]`, and `validate_ai_explanation(payload, package) -> AIExplanationContent`.

- [ ] **Step 1: Write failing evidence tests**

```python
def test_evidence_package_contains_only_verified_summary_fields():
    package = build_ai_evidence(verified_insight())
    assert package.numbers == ("10", "55")
    assert "customer_email" not in package.prompt_payload
    assert package.project_id == "prj_1"

def test_evidence_package_fails_closed_when_pii_is_present():
    with pytest.raises(AIEvidenceError, match="PII"):
        build_ai_evidence(verified_insight(pii=True))
```

- [ ] **Step 2: Run evidence tests to verify failure**

Run: `pytest backend/tests/test_ai_evidence.py -v`

Expected: FAIL because `build_ai_evidence` does not exist.

- [ ] **Step 3: Implement evidence builder and stable hash**

Create a minimal immutable dataclass with `workspace_id`, `project_id`, `insight_id`, `numbers`, `summary`, `scope`, `confidence`, `limitations`, `recommended_next_check`, `trace_refs`, `prompt_payload`, and SHA-256 `evidence_hash`. Read only verified insight fields and reject PII or missing evidence before a provider can be called.

- [ ] **Step 4: Write failing output policy tests**

```python
def test_validator_rejects_number_not_in_evidence():
    with pytest.raises(AIOutputValidationError, match="number"):
        validate_ai_explanation({"summary": "60 kayıt var", ...}, package(numbers=("10",)))

def test_validator_requires_limitations_and_noncausal_language():
    result = validate_ai_explanation({"summary": "İlişkili görünüyor.", "limitations": ["Fiyat verisi yok."], "next_check": "Fiyatı ekleyin."}, package)
    assert result.summary == "İlişkili görünüyor."
```

- [ ] **Step 5: Implement versioned prompt and strict JSON validator**

Prompt `INSIGHT_EXPLANATION_V1` must demand Turkish JSON keys `summary`, `limitations`, `next_check`; state that no new number/cause may be asserted. Validator rejects non-object responses, PII patterns, numbers outside allowlist, `neden oldu`/`sebep oldu` language, missing scope/limitations, and unbounded output length.

- [ ] **Step 6: Run focused tests and commit**

Run: `pytest backend/tests/test_ai_evidence.py backend/tests/test_ai_output_validator.py -v`

Expected: PASS.

Commit:

```bash
git add backend/app/ai/evidence.py backend/app/ai/prompts.py backend/app/ai/validator.py backend/tests/test_ai_evidence.py backend/tests/test_ai_output_validator.py
git commit -m "feat: validate evidence-only AI explanations"
```

## Task 3: Durable Project-Scoped AI Explanation Records

**Files:**
- Create: `backend/migrations/013_ai_explanations.sql`
- Create: `backend/app/models/ai_explanations.py`
- Modify: `backend/tests/test_db.py`
- Test: `backend/tests/test_ai_explanations_repository.py`

**Consumes:** Task 2 `AIEvidencePackage` and validated `AIExplanationContent`.

**Produces:** `AIExplanationRepository.create/list_for_insight/get_for_project` with in-memory and PostgreSQL implementations.

- [ ] **Step 1: Write failing repository tests**

```python
def test_repository_scopes_explanation_to_project():
    record = repository.create(completed_explanation(project_id="prj_a"))
    assert repository.get_for_project("ws_1", "prj_a", record.id).id == record.id
    assert repository.get_for_project("ws_1", "prj_b", record.id) is None
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest backend/tests/test_ai_explanations_repository.py -v`

Expected: FAIL because the repository module does not exist.

- [ ] **Step 3: Add migration and repository**

Create `ai_explanations` with UUID id, foreign-keyed `workspace_id`, `project_id`, `insight_id`, provider/model/prompt_version, evidence hash, state, safe response JSON, safe error code, requested/completed timestamps and indexes on `(workspace_id, project_id, insight_id, created_at DESC)`. Do not persist API key, raw source rows or an unredacted provider request. Implement matching in-memory and PostgreSQL adapters.

- [ ] **Step 4: Add migration contract test and run repository tests**

Run: `pytest backend/tests/test_ai_explanations_repository.py backend/tests/test_db.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/migrations/013_ai_explanations.sql backend/app/models/ai_explanations.py backend/tests/test_ai_explanations_repository.py backend/tests/test_db.py
git commit -m "feat: persist project-scoped AI explanations"
```

## Task 4: Insight Agent Service and Protected API

**Files:**
- Create: `backend/app/services/ai_explanations.py`
- Modify: `backend/app/main.py`, `backend/app/core/errors.py`
- Test: `backend/tests/test_ai_explanations_api.py`

**Consumes:** Tasks 1–3; `project_insight_repository()` and existing company/project ownership checks in `main.py`.

**Produces:** `POST /api/workspaces/{workspace_id}/projects/{project_id}/insights/{insight_id}/ai-explanations` and `GET` list endpoint.

- [ ] **Step 1: Write failing API tests**

```python
def test_create_ai_explanation_returns_unavailable_without_configured_llm(client, verified_project_insight):
    response = client.post(verification_url(verified_project_insight))
    assert response.status_code == 200
    assert response.json()["state"] == "unavailable"
    assert response.json()["error_code"] == "LLM_NOT_CONFIGURED"

def test_ai_explanation_rejects_insight_from_another_project(client, insight_in_project_b):
    response = client.post(url_for_project_a(insight_in_project_b))
    assert response.status_code == 404
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest backend/tests/test_ai_explanations_api.py -v`

Expected: FAIL because no AI explanation route exists.

- [ ] **Step 3: Implement `InsightExplanationService`**

`create(workspace_id, project_id, insight_id)` must load only a verified insight from the matching project, build evidence, return/persist unavailable when LLM is disabled, invoke the provider when enabled, validate the JSON output, and persist `completed` or `rejected` records. Map provider failures to safe states and error codes. The response must never include a provider key or the raw provider payload.

- [ ] **Step 4: Implement API routes and dependency wiring**

Construct the service from `SETTINGS`, provider and explanation repository in app state. Preserve in-memory behavior for unit tests and PostgreSQL behavior under Compose. Use existing workspace/company/project scoping helpers before service invocation.

- [ ] **Step 5: Run API and regression tests**

Run: `pytest backend/tests/test_ai_explanations_api.py backend/tests/test_company_projects.py backend/tests/test_insight_policy.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/ai_explanations.py backend/app/main.py backend/app/core/errors.py backend/tests/test_ai_explanations_api.py
git commit -m "feat: add project-scoped AI explanation API"
```

## Task 5: Insight UI Explanation Flow

**Files:**
- Modify: `frontend/src/features/insights/insightApi.ts`
- Modify: `frontend/src/features/insights/InsightWorkspace.tsx`, `frontend/src/features/insights/InsightWorkspace.test.tsx`
- Modify: `frontend/src/styles.css`
- Test: `frontend/src/features/insights/insightApi.test.ts`, `frontend/src/features/insights/InsightWorkspace.test.tsx`

**Consumes:** Task 4 API response `{id, state, content, error_code, created_at}`.

**Produces:** An accessible `AI ile açıkla` action and a project-contextual, evidence-labeled result panel.

- [ ] **Step 1: Write failing frontend tests**

```tsx
it("renders an AI explanation action for a verified insight", () => {
  const html = renderToString(<Insights initialInsights={insights} ... />)
  expect(html).toContain("AI ile açıkla")
  expect(html).toContain("Doğrulanmış kanıttan üretilen açıklama")
})

it("maps unavailable response to configuration guidance", async () => {
  fetchMock.mockResponseOnce(JSON.stringify({ state: "unavailable", error_code: "LLM_NOT_CONFIGURED" }))
  await expect(createAIExplanation("ws", "prj", "ins")).resolves.toMatchObject({ state: "unavailable" })
})
```

- [ ] **Step 2: Run tests to verify failure**

Run: `cd frontend && npm test -- --run InsightWorkspace.test.tsx insightApi.test.ts`

Expected: FAIL because no AI explanation client/action exists.

- [ ] **Step 3: Implement API client and UI states**

Add typed `AIExplanation` client functions with workspace/project/insight IDs. For verified insights, render a button with tooltip; disabled/unavailable state says “Yapay zekâ bağlantısı henüz yapılandırılmadı”. Render loading, completed, rejected and retryable-unavailable states without replacing evidence, confidence or limitations.

- [ ] **Step 4: Run frontend focused tests and production build**

Run: `cd frontend && npm test -- --run InsightWorkspace.test.tsx insightApi.test.ts && npm run build`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/features/insights/insightApi.ts frontend/src/features/insights/InsightWorkspace.tsx frontend/src/features/insights/InsightWorkspace.test.tsx frontend/src/features/insights/insightApi.test.ts frontend/src/styles.css
git commit -m "feat: explain verified insights with AI"
```

## Task 6: End-to-End Validation and Operator Guidance

**Files:**
- Create: `backend/tests/test_nvidia_agentic_e2e.py`
- Modify: `README.md`, `.env.example`
- Test: existing Compose and frontend suites.

**Consumes:** Tasks 1–5.

**Produces:** Reproducible fake-provider E2E coverage and documented, opt-in real NVIDIA smoke procedure.

- [ ] **Step 1: Write failing fake-provider end-to-end test**

```python
def test_verified_insight_gets_only_its_project_safe_ai_explanation(compose_client, fake_nvidia_provider):
    insight = create_verified_insight_for_project(compose_client, "prj_august")
    explanation = request_ai_explanation(compose_client, "prj_august", insight.id)
    assert explanation["state"] == "completed"
    assert fake_nvidia_provider.last_request["contains_pii"] is False
    assert fetch_project_explanations(compose_client, "prj_july") == []
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest backend/tests/test_nvidia_agentic_e2e.py -v`

Expected: FAIL until the full service and API chain are wired.

- [ ] **Step 3: Complete any minimal wiring exposed by the E2E test**

Keep fixes scoped to the failing contract. Do not add a real NVIDIA key to tests. Verify container environment forwarding has no frontend secret exposure.

- [ ] **Step 4: Run all required verification**

Run:

```bash
pytest backend/tests/test_llm_config.py backend/tests/test_nvidia_provider.py backend/tests/test_ai_evidence.py backend/tests/test_ai_output_validator.py backend/tests/test_ai_explanations_repository.py backend/tests/test_ai_explanations_api.py backend/tests/test_nvidia_agentic_e2e.py -v
pytest backend/tests -q
cd frontend && npm test -- --run && npm run build
docker compose up -d --build
docker compose exec -T api pytest backend/tests/test_nvidia_agentic_e2e.py -v
```

Expected: every command exits 0; real NVIDIA provider remains disabled unless the user supplied variables.

- [ ] **Step 5: Document configuration and opt-in smoke test**

Document copying `.env.example` to `.env`, setting the six `TRUVEN_LLM_*` values, restarting Compose, and sending a synthetic non-PII verified evidence fixture. State that NVIDIA API Catalog free/development access can be rate-limited and must not be treated as production availability.

- [ ] **Step 6: Commit**

```bash
git add backend/tests/test_nvidia_agentic_e2e.py README.md .env.example
git commit -m "test: validate NVIDIA agentic insight workflow"
```

## Task 7: Ask AI Follow-Up Slice

**Files:**
- Modify: `backend/app/models/ai_explanations.py`, `backend/app/services/ai_explanations.py`, `backend/app/main.py`
- Modify: `frontend/src/features/insights/insightApi.ts`, `frontend/src/features/insights/InsightWorkspace.tsx`
- Test: `backend/tests/test_ask_ai_api.py`, `frontend/src/features/insights/InsightWorkspace.test.tsx`

**Consumes:** Completed explanation records and all safety contracts from Tasks 1–6.

**Produces:** Project-scoped natural-language question/answer endpoint sourced only from verified evidence.

- [ ] **Step 1: Write failing project-isolation and policy tests**

```python
def test_ask_ai_cannot_use_insight_from_another_project(client):
    response = client.post(project_a_question_url, json={"question": "Eylül içgörüsünü açıkla", "insight_ids": [project_b_insight_id]})
    assert response.status_code == 404

def test_ask_ai_rejects_unverified_evidence(client):
    response = client.post(question_url, json={"question": "Ne dikkat çekiyor?", "insight_ids": [unverified_id]})
    assert response.status_code == 422
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest backend/tests/test_ask_ai_api.py -v`

Expected: FAIL because no Ask AI endpoint exists.

- [ ] **Step 3: Implement minimal evidence-only Ask AI contract**

Accept a bounded question and zero or more verified insight IDs from the selected project. Build a combined bounded Evidence Package, invoke the same provider/validator path, and persist question/answer as an AI explanation record extension. Do not introduce conversation memory across projects.

- [ ] **Step 4: Add UI and verify**

Render the question box only when the selected project has verified insights. Show source insight labels and the same provenance/policy states as Task 5.

Run: `pytest backend/tests/test_ask_ai_api.py -v && cd frontend && npm test -- --run InsightWorkspace.test.tsx && npm run build`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/models/ai_explanations.py backend/app/services/ai_explanations.py backend/app/main.py backend/tests/test_ask_ai_api.py frontend/src/features/insights/insightApi.ts frontend/src/features/insights/InsightWorkspace.tsx frontend/src/features/insights/InsightWorkspace.test.tsx
git commit -m "feat: add evidence-only project Ask AI"
```
