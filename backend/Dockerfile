FROM python:3.11-slim AS runtime-base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr fonts-dejavu-core poppler-utils && rm -rf /var/lib/apt/lists/*
RUN groupadd --gid 10001 truven && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin truven
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY backend/app /app/app
COPY backend/migrations /app/migrations

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime-base AS test

COPY backend/requirements-test.txt /tmp/requirements-test.txt
RUN pip install --no-cache-dir -r /tmp/requirements-test.txt
COPY backend/tests /app/tests
COPY backend/pyproject.toml /app/pyproject.toml
COPY requirements.txt /app/requirements.txt
COPY backend/Dockerfile /app/backend/Dockerfile
COPY backend/requirements-test.txt /app/backend/requirements-test.txt
COPY docker-compose.yml /app/docker-compose.yml
COPY docs /app/docs
COPY infra /app/infra
COPY frontend/Dockerfile /app/frontend/Dockerfile
# Keep the worker/UI contracts available to the backend integration suite.
COPY frontend/src/features/jobs/jobStageLabels.json /frontend/src/features/jobs/jobStageLabels.json
COPY frontend/src/features/jobs/jobFailureMessages.json /frontend/src/features/jobs/jobFailureMessages.json

FROM runtime-base AS runtime

USER 10001:10001
