CREATE TABLE connection_candidates (
  id UUID PRIMARY KEY,
  workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  left_dataset_id UUID NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
  right_dataset_id UUID NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
  result JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX connection_candidates_project_created_idx
  ON connection_candidates (project_id, created_at DESC);

ALTER TABLE evidence_packages
  ADD COLUMN project_id UUID REFERENCES projects(id) ON DELETE CASCADE;

ALTER TABLE insights
  ADD COLUMN project_id UUID REFERENCES projects(id) ON DELETE CASCADE;

ALTER TABLE insights
  ADD COLUMN dataset_id UUID REFERENCES datasets(id) ON DELETE SET NULL;

CREATE INDEX evidence_packages_project_created_idx
  ON evidence_packages (project_id, created_at DESC);

CREATE INDEX insights_project_created_idx
  ON insights (project_id, created_at DESC);
