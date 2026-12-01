#!/usr/bin/env python3
"""Rehearse local release behavior with synthetic data in disposable Compose services."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4
import zipfile


ROOT = Path(__file__).resolve().parents[2]


def rehearsal_environment(api_port, web_port, minio_port, reviewer, token):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("TRUVEN_", "POSTGRES_", "MINIO_", "S3_", "COMPOSE_"))
           and key not in ("DATABASE_URL", "REDIS_URL")}
    env.update(POSTGRES_DB="truven", POSTGRES_USER="truven", POSTGRES_PASSWORD=uuid4().hex,
               MINIO_ROOT_USER="rehearsal", MINIO_ROOT_PASSWORD=uuid4().hex,
               S3_BUCKET="rehearsal", TRUVEN_ENV="development", TRUVEN_BIND_HOST="127.0.0.1",
               TRUVEN_API_PORT=str(api_port), TRUVEN_WEB_PORT=str(web_port),
               TRUVEN_MINIO_CONSOLE_PORT=str(minio_port), TRUVEN_LLM_API_KEY="",
               TRUVEN_LLM_MODEL="", TRUVEN_AUTH_TOKEN_SUBJECTS_JSON=json.dumps({token: reviewer}),
               TRUVEN_CORS_ORIGINS_JSON='["https://web.staging.example"]')
    return env


def compose_command(project, *args):
    if not re.fullmatch(r"truven-check-[0-9a-f]{12}", project):
        raise ValueError("Only a generated rehearsal project may be managed")
    return ["docker", "compose", "--file", str(ROOT / "docker-compose.yml"), "--project-directory", str(ROOT), "--env-file",
            str(ROOT / ".env.example"), "--project-name", project, *args]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Rehearsal:
    def __init__(self):
        self.project = "truven-check-" + uuid4().hex[:12]
        self.workspace, self.reviewer, self.token = str(uuid4()), str(uuid4()), uuid4().hex
        ports = set()
        while len(ports) < 3:
            ports.add(free_port())
        ports = list(ports)
        self.env = rehearsal_environment(*ports, self.reviewer, self.token)
        self.origin = "http://127.0.0.1:" + str(ports[0])
        self.web_origin = "http://127.0.0.1:" + str(ports[1])
        self.report = {"project": self.project, "environment": "local-disposable",
                       "synthetic_data_only": True, "external_ai_disabled": True,
                       "checks": {}, "correlation_ids": []}

    def compose(self, *args, input=None, timeout=300):
        result = subprocess.run(compose_command(self.project, *args), cwd=ROOT, env=self.env,
                                input=input, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=timeout)
        if result.returncode:
            # Keep credential-bearing command output out of reports and terminal logs.
            raise RuntimeError("Compose operation failed: " + " ".join(args[:3]))
        return result.stdout

    def request(self, path, data=None, *, raw=None, content_type=None, status=200, token=None):
        headers = {}
        if data is not None:
            raw, content_type = json.dumps(data).encode(), "application/json"
        if content_type:
            headers["Content-Type"] = content_type
        if token:
            headers["Authorization"] = "Bearer " + token
        request = Request(self.origin + path, data=raw, headers=headers)
        try:
            response = urlopen(request, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            body = response.read()
            if response.code != status:
                raise RuntimeError("HTTP {} for {} (expected {})".format(response.code, path, status))
            correlation = response.headers.get("X-Correlation-ID")
            if correlation and correlation not in self.report["correlation_ids"]:
                self.report["correlation_ids"].append(correlation)
            return json.loads(body) if "application/json" in response.headers.get("Content-Type", "") else body

    def ready(self):
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                self.request("/ready")
                return
            except (OSError, RuntimeError):
                time.sleep(0.5)
        raise RuntimeError("Isolated API did not become ready")

    def poll(self, path, timeout=90):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = self.request(path)
            if result["state"] == "COMPLETED":
                return result
            if result["state"] in ("FAILED", "CANCELLED", "WAITING_FOR_REVIEW", "PAUSED"):
                raise RuntimeError("Unexpected job state: " + result["state"])
            time.sleep(0.3)
        raise RuntimeError("Background job timed out: " + path)

    def job(self, path, data):
        started = self.request(path, data, status=202)
        return self.poll(path + "/" + started["id"])

    def sql(self, sql, database="truven"):
        return self.compose("exec", "-T", "postgres", "psql", "-U", "truven", "-d", database,
                            "-v", "ON_ERROR_STOP=1", "-At", "-c", sql)

    def check_browser_origins(self):
        for origin, expected in (("https://web.staging.example", 200),
                                 ("https://web.staging.example.attacker.invalid", 400)):
            request = Request(self.origin + "/health", method="OPTIONS", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type"})
            try:
                response = urlopen(request, timeout=15)
            except HTTPError as error:
                response = error
            with response:
                assert response.code == expected
                assert response.headers.get("Access-Control-Allow-Origin") == (origin if expected == 200 else None)
        with urlopen(Request(self.origin + "/health", headers={"Origin": "https://web.staging.example"}), timeout=15) as response:
            assert response.headers.get("Access-Control-Allow-Origin") == "https://web.staging.example"
            assert "X-Correlation-ID" in response.headers.get("Access-Control-Expose-Headers", "")
            assert response.headers.get("X-Correlation-ID")
        self.report["checks"]["explicit_cors_allowlist_and_preflight"] = True

    def upload(self, project_path, filename, content):
        boundary = uuid4().hex
        raw = ("--{}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{}\"\r\n"
               "Content-Type: text/csv\r\n\r\n".format(boundary, filename)).encode()
        raw += content + ("\r\n--{}--\r\n".format(boundary)).encode()
        started = self.request(project_path + "/imports/jobs", raw=raw,
                               content_type="multipart/form-data; boundary=" + boundary, status=202)
        result = self.poll(project_path + "/imports/jobs/" + started["id"])["result"]
        return result["submissions"][0]["dataset_id"]

    def e2e(self):
        self.check_browser_origins()
        workspace = "/api/workspaces/" + self.workspace
        company = self.request(workspace + "/companies", {"name": "Synthetic release check"}, status=201)
        with urlopen(self.web_origin + "/", timeout=15) as response:
            assert b'id="root"' in response.read()
        with urlopen(self.web_origin + workspace + "/companies", timeout=15) as response:
            assert json.load(response)["items"][0]["id"] == company["id"]
        self.report["checks"]["static_web_and_same_origin_api_proxy"] = True
        base = workspace + "/companies/" + company["id"] + "/projects"
        project = self.request(base, {"name": "Synthetic sales"}, status=201)
        other = self.request(base, {"name": "Isolation control"}, status=201)
        path = workspace + "/projects/" + project["id"]
        other_path = workspace + "/projects/" + other["id"]
        self.sql("INSERT INTO users(id, external_subject) VALUES ('{}', 'release-reviewer'); "
                 "INSERT INTO workspace_members(workspace_id,user_id,role) VALUES ('{}','{}','owner');"
                 .format(self.reviewer, self.workspace, self.reviewer))
        left = self.upload(path, "sales.csv", ("customer_id,sales\n" + "\n".join(
            "c{0},{1}".format(i, 100 + i * 10) for i in range(1, 31)) + "\n").encode())
        right = self.upload(path, "segments.csv", ("customer_id,segment\n" + "\n".join(
            "c{},GroupA".format(i) for i in range(1, 31)) + "\n").encode())
        versions = self.request(path + "/clean-versions")["items"]
        clean = next(item for item in versions if item["dataset_id"] == left)
        assert clean["row_count"] == 30
        self.report["checks"]["durable_import_and_clean_version"] = True
        raw_version = next(item["raw_version_id"] for item in self.request(path + "/datasets")["items"] if item["id"] == left)
        self.request(path + "/dataset-versions/" + raw_version + "/exports/CSV/jobs",
                     {"name": "Must reject raw version"}, status=422)
        self.report["checks"]["raw_export_rejected"] = True
        review = self.request("/api/reviews", {"workspace_id": self.workspace, "project_id": project["id"],
                              "subject_ref": left + ":release-check"}, status=201)
        decision_path = "/api/reviews/" + review["id"] + "/decisions"
        self.request(decision_path, {"decision": "APPROVE"}, status=401)
        decision = self.request(decision_path, {"decision": "APPROVE"}, token=self.token)
        assert decision["actor_id"] == self.reviewer
        assert self.request(path + "/reviews")["items"] == []
        self.report["checks"]["authenticated_review_and_unauthorized_rejection"] = True
        analysis_start = self.request(path + "/datasets/" + left + "/analysis/agentic/jobs", {}, status=202)
        analysis = self.poll(path + "/analysis/" + analysis_start["id"])
        assert analysis["items"]
        self.report["checks"]["async_registered_tool_analysis"] = True
        connection = self.request(path + "/connections", {"left_dataset_id": left, "right_dataset_id": right}, status=201)
        assert connection["result"]["coverage"] == 100
        insight = self.request(path + "/datasets/" + left + "/insights", {}, status=201)
        insight_id = insight["id"]
        self.report["checks"]["connection_and_verified_insight"] = True
        artifacts = []
        for kind in ("CSV", "XLSX"):
            result = self.job(path + "/dataset-versions/" + clean["id"] + "/exports/" + kind + "/jobs",
                              {"name": "Synthetic clean " + kind})["result"]
            artifacts.append(result)
        artifacts.append(self.job(path + "/exports/evidence-pdf/jobs", {"name": "Synthetic evidence",
            "evidence": {"source": "Synthetic sales", "scope": "30 rows", "confidence": "HIGH",
                         "limitations": "No causal inference"}})["result"])
        draft = self.job(path + "/manager-report-draft/jobs", {"insight_ids": [insight_id]})["result"]
        assert draft["evidence"]["insight_count"] == 1
        artifacts.append(self.job(path + "/manager-report-pdf/jobs",
            {"name": "Synthetic manager report", "insight_ids": [insight_id]})["result"])
        artifacts.append(self.job(path + "/exports/project-package/jobs", {"name": "Synthetic package"})["result"])
        hashes = {}
        for artifact in artifacts:
            content = self.request(path + "/exports/" + artifact["id"] + "/download")
            kind = artifact["export_type"]
            if kind == "PDF":
                assert content.startswith(b"%PDF")
            elif kind in ("ZIP", "XLSX"):
                assert zipfile.is_zipfile(io.BytesIO(content))
            else:
                assert b"customer_id,sales" in content
            hashes[artifact["id"]] = hashlib.sha256(content).hexdigest()
            self.request(other_path + "/exports/" + artifact["id"] + "/download", status=404)
        assert self.request(other_path + "/datasets")["items"] == []
        assert self.request(other_path + "/insights")["items"] == []
        assert self.request(other_path + "/exports")["items"] == []
        self.report["checks"]["all_five_async_report_flows_and_downloads"] = True
        self.report["checks"]["cross_project_isolation"] = True
        self.compose("restart", "api", "worker")
        self.ready()
        assert len(self.request(path + "/exports")["items"]) == 5
        assert self.request(path + "/insights")["items"][0]["id"] == insight_id
        for artifact_id, digest in hashes.items():
            content = self.request(path + "/exports/" + artifact_id + "/download")
            assert hashlib.sha256(content).hexdigest() == digest
        self.report["checks"]["api_worker_restart_persistence"] = True
        self.report["artifact_count"] = len(artifacts)

    def database_snapshot(self, database):
        tables = self.sql("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename", database).decode().splitlines()
        snapshot = {}
        for table in tables:
            quoted = '"' + table.replace('"', '""') + '"'
            rows = self.sql("COPY (SELECT row_to_json(t)::text AS row FROM {} t ORDER BY row_to_json(t)::text) TO STDOUT".format(quoted), database)
            snapshot[table] = hashlib.sha256(rows).hexdigest()
        return snapshot

    def restore(self):
        self.compose("stop", "worker")
        before = self.database_snapshot("truven")
        dump = self.compose("exec", "-T", "postgres", "pg_dump", "-U", "truven", "-d", "truven", "-Fc", "--no-owner", "--no-acl")
        self.compose("exec", "-T", "postgres", "createdb", "-U", "truven", "restore_check")
        self.compose("exec", "-T", "postgres", "pg_restore", "-U", "truven", "-d", "restore_check",
                     "--exit-on-error", "--no-owner", "--no-acl", input=dump)
        assert before == self.database_snapshot("restore_check")
        self.report["checks"]["postgres_logical_restore_all_table_hashes"] = True
        self.report["restored_table_count"] = len(before)
        self.report["postgres_dump_sha256"] = hashlib.sha256(dump).hexdigest()
        storage_check = '''import hashlib, json
from app.config import load_settings
import boto3
s = load_settings()
c = boto3.client('s3', endpoint_url=s.s3_endpoint_url, aws_access_key_id=s.s3_access_key, aws_secret_access_key=s.s3_secret_key)
target = 'restore-check'
c.create_bucket(Bucket=target)
count = 0
for page in c.get_paginator('list_objects_v2').paginate(Bucket=s.s3_bucket):
    for obj in page.get('Contents', []):
        key = obj['Key']
        data = c.get_object(Bucket=s.s3_bucket, Key=key)['Body'].read()
        c.put_object(Bucket=target, Key=key, Body=data)
        restored = c.get_object(Bucket=target, Key=key)['Body'].read()
        assert hashlib.sha256(data).digest() == hashlib.sha256(restored).digest()
        count += 1
assert count > 0
print(json.dumps({'restored_object_count': count}))
'''
        result = json.loads(self.compose("exec", "-T", "api", "python", "-c", storage_check))
        self.report.update(result)
        self.report["checks"]["object_storage_roundtrip_all_object_hashes"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "test-artifacts/local-release-check.json")
    args = parser.parse_args()
    run = Rehearsal()
    run.report["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        print("Starting isolated local services: " + run.project, flush=True)
        run.compose("up", "-d", "--build", "api", "worker", "web")
        run.ready()
        print("Checking durable import, review, reports, isolation and restart...", flush=True)
        run.e2e()
        print("Checking PostgreSQL and object storage restore...", flush=True)
        run.restore()
        run.report["status"] = "passed"
    except Exception as error:
        run.report["status"] = "failed"
        run.report["failure"] = str(error) if not isinstance(error, AssertionError) else "Assertion failed"
        raise
    finally:
        print("Cleaning only the generated rehearsal services and volumes...", flush=True)
        try:
            run.compose("down", "--volumes", "--remove-orphans")
            run.report["cleanup_completed"] = True
        except Exception:
            run.report["cleanup_completed"] = False
            if run.report.get("status") == "passed":
                run.report["status"] = "cleanup_failed"
        run.report["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(run.report, ensure_ascii=False, indent=2) + "\n")
        print("Evidence: " + str(args.output), flush=True)
    if run.report["status"] != "passed":
        raise RuntimeError("Rehearsal cleanup was not completed")


if __name__ == "__main__":
    main()
