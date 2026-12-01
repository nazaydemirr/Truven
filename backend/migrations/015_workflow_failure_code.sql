ALTER TABLE analysis_jobs
  ADD COLUMN IF NOT EXISTS failure_code TEXT;

CREATE INDEX IF NOT EXISTS analysis_jobs_failure_code_idx
  ON analysis_jobs (workspace_id, state, failure_code, created_at DESC);
