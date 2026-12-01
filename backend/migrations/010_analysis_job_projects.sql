CREATE TABLE analysis_job_projects (
  analysis_job_id UUID PRIMARY KEY REFERENCES analysis_jobs(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX analysis_job_projects_project_idx ON analysis_job_projects (project_id);
