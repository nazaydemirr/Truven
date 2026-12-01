ALTER TABLE analysis_jobs
  ADD COLUMN IF NOT EXISTS parent_job_id UUID REFERENCES analysis_jobs(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS job_group_id UUID;

UPDATE analysis_jobs
SET job_group_id = id
WHERE job_group_id IS NULL;

CREATE INDEX IF NOT EXISTS analysis_jobs_parent_job_idx
  ON analysis_jobs (parent_job_id);

CREATE INDEX IF NOT EXISTS analysis_jobs_group_idx
  ON analysis_jobs (workspace_id, job_group_id, created_at DESC);
