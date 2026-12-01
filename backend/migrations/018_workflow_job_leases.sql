ALTER TABLE analysis_jobs
  ADD COLUMN IF NOT EXISTS lease_owner TEXT,
  ADD COLUMN IF NOT EXISTS lease_expires_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS analysis_jobs_stale_lease_idx
  ON analysis_jobs (lease_expires_at)
  WHERE state = 'RUNNING';
