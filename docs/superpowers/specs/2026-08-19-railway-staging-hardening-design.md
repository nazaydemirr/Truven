# Railway Staging Hardening Design

## Goal

Prepare a repeatable Railway staging deployment without creating any external resource. The deployment must run the web UI as a production static build, keep API and worker separate, and expose only the API and web UI publicly.

## Selected Approach

Use three deployable service definitions from the existing repository:

- `web`: a multi-stage Node build followed by a small static web server. It receives only `VITE_API_ORIGIN` at build time.
- `api`: the existing FastAPI image with its `/ready` health check and no embedded secrets.
- `worker`: the same backend image with `python -m app.worker`; it has no public endpoint.

Railway-managed PostgreSQL and Redis plus a separately managed S3-compatible bucket remain configuration dependencies. The repository contains placeholders and validation only; it never creates those resources or stores their values.

## Runtime Contract

API and worker receive the same private runtime dependencies:

- `DATABASE_URL`
- `REDIS_URL`
- `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`
- optional `TRUVEN_LLM_*` variables

The web service receives only `VITE_API_ORIGIN`, pointing to the deployed API URL. No database, queue, object-storage or LLM secret is present in the frontend image or browser bundle.

## Service Lifecycle

1. A single migration release command completes before API and worker are started.
2. API starts and passes `/ready`.
3. Worker starts privately and consumes Redis jobs.
4. Web serves the compiled Vite artifact and calls the API via its configured public URL.

Failure to provide any required private dependency is a deployment configuration error, not an application fallback. The worker never receives a public route.

## Validation

- Frontend production image runs a compiled artifact rather than `vite dev`.
- Backend and frontend test/build commands remain green.
- A static configuration check verifies that Railway service roles, health endpoint, migration command and secret boundaries are documented.
- The staging runbook requires `/health`, `/ready`, upload-to-export UAT, and a non-PII AI smoke test when AI is enabled.

## Non-Goals

- Creating Railway services, databases, buckets, domains or paid resources.
- Configuring OAuth/Google Drive, production sandboxing, backup retention or a managed secret manager.
- Treating Railway staging as production approval.
