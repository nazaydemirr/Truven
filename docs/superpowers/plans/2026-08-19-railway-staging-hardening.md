# Railway Staging Hardening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the frontend deploy as a production static artifact and document a safe, repeatable Railway staging service contract without creating external resources.

**Architecture:** Replace the frontend development-server container with a multi-stage Vite build served by Nginx. Keep API and worker on the existing backend image, but document them as separate Railway services with migration as a one-shot release command and all private dependencies supplied by Railway secrets.

**Tech Stack:** Vite, React, Nginx Alpine, Docker Compose, FastAPI, pytest, Vitest.

**Spec:** `docs/superpowers/specs/2026-08-19-railway-staging-hardening-design.md`

## Global Constraints

- No Railway project, service, database, bucket, domain or paid resource is created.
- The web image receives only `VITE_API_ORIGIN` at build time.
- API/worker secrets never enter the frontend image, static bundle, source control or logs.
- API and worker remain separate; worker has no public endpoint.
- Database migration is a single release action before API and worker start.

---

### Task 1: Production frontend container

**Files:**
- Create: `frontend/nginx.conf`
- Modify: `frontend/Dockerfile`
- Modify: `docker-compose.yml`
- Test: `backend/tests/test_deployment_runbook.py`

**Interfaces:**
- Consumes: Docker build argument `VITE_API_ORIGIN`.
- Produces: Nginx service on port `80` serving `frontend/dist` and a bundle with the configured API origin.

- [x] **Step 1: Write the failing production-container contract test.**

```python
def test_frontend_dockerfile_builds_static_artifact_without_vite_dev_server():
    dockerfile = Path("frontend/Dockerfile").read_text(encoding="utf-8")
    assert "RUN npm run build" in dockerfile
    assert "FROM nginx:1.27-alpine" in dockerfile
    assert "npm run dev" not in dockerfile
```

- [x] **Step 2: Run the focused test to verify the production-container contract fails.**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_deployment_runbook.py -q`

Expected: FAIL because the current Dockerfile starts `vite dev`.

- [x] **Step 3: Add the minimal test-safe API-origin reader and the multi-stage container.**

```dockerfile
FROM node:24-alpine AS build
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci
COPY frontend ./
ARG VITE_API_ORIGIN=""
ENV VITE_API_ORIGIN=$VITE_API_ORIGIN
RUN npm run build

FROM nginx:1.27-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
```

Use an Nginx configuration with `try_files $uri $uri/ /index.html;` so client-side navigation stays available.
For local Compose, proxy `/api/` to `api:8000` and map host port `5173` to Nginx port `80`.

- [x] **Step 4: Run the production-container contract test, frontend suite, production build and an image smoke check.**

Run:

```bash
PYTHONPATH=backend python3 -m pytest backend/tests/test_deployment_runbook.py -q
cd frontend && npm test -- --run && npm run build
docker build --build-arg VITE_API_ORIGIN=https://api.staging.example -f frontend/Dockerfile -t truven-web-staging-smoke .
```

Expected: the test/build pass and image creation completes without exposing database, queue, storage or LLM variables.

### Task 2: Railway staging service contract

**Files:**
- Modify: `infra/runbooks/RAILWAY.md`
- Modify: `infra/runbooks/DEPLOYMENT.md`
- Modify: `backend/tests/test_deployment_runbook.py`

**Interfaces:**
- Consumes: `backend/Dockerfile`, `frontend/Dockerfile`, the provider variables in `.env.example`.
- Produces: exact web/API/worker/migration role definitions and the complete secret boundary for staging operators.

- [x] **Step 1: Write a failing runbook contract assertion.**

```python
def test_railway_runbook_requires_static_web_and_private_worker():
    runbook = Path("infra/runbooks/RAILWAY.md").read_text(encoding="utf-8")
    assert "VITE_API_ORIGIN" in runbook
    assert "Nginx" in runbook
    assert "worker'a public HTTP endpoint vermeyin" in runbook
    assert "python -m app.migrate" in runbook
```

- [x] **Step 2: Run the focused test to verify the contract is missing.**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_deployment_runbook.py -q`

Expected: FAIL because static-web build input and the explicit migration command are not yet documented.

- [x] **Step 3: Document the service definitions and verification order.**

Add exact Railway service roles:

```text
web: frontend/Dockerfile, public route, build arg VITE_API_ORIGIN=https://<api-domain>
api: backend/Dockerfile, public route, health check /ready
worker: backend/Dockerfile, start command python -m app.worker, no public route
migrate: backend/Dockerfile, one-shot command python -m app.migrate, no public route
```

Record that only API/worker/migrate receive private provider and optional `TRUVEN_LLM_*` variables.

- [x] **Step 4: Run the runbook tests.**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_deployment_runbook.py -q`

Expected: PASS.

### Task 3: Local staging-image verification and release gate

**Files:**
- Modify: `docs/RELEASE_GATE.md`
- Test: `backend/tests/test_deployment_runbook.py`, frontend suite

**Interfaces:**
- Consumes: the production web image and Railway runbook contract.
- Produces: a release gate that distinguishes local verification from externally authorized staging deployment.

- [x] **Step 1: Write a failing documentation assertion for the production frontend image check.**

```python
def test_release_gate_mentions_the_static_web_image_smoke_check():
    gate = Path("docs/RELEASE_GATE.md").read_text(encoding="utf-8")
    assert "frontend/Dockerfile" in gate
    assert "VITE_API_ORIGIN" in gate
```

- [x] **Step 2: Run the focused test to verify the release gate lacks the check.**

Run: `PYTHONPATH=backend python3 -m pytest backend/tests/test_deployment_runbook.py -q`

Expected: FAIL until the release gate contains the static-image smoke check.

- [x] **Step 3: Add the non-destructive release gate command and staging boundary.**

Add this command to the automated evidence section:

```bash
docker build --build-arg VITE_API_ORIGIN=https://api.staging.example -f frontend/Dockerfile -t truven-web-staging-smoke .
```

State that it validates image construction only and does not create Railway resources or prove production readiness.

- [x] **Step 4: Run complete local verification.**

Run:

```bash
PYTHONPATH=backend python3 -m pytest backend/tests -q
cd frontend && npm test -- --run && npm run build
docker compose --profile test run --build --rm db-test
docker build --build-arg VITE_API_ORIGIN=https://api.staging.example -f frontend/Dockerfile -t truven-web-staging-smoke .
```

Expected: all commands pass; no cloud service is created.
