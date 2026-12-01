-- Reconcile databases that were initialized by an older container image which
-- recorded migration 009 as unavailable. New records must remain project-scoped.
ALTER TABLE evidence_packages
  ADD COLUMN IF NOT EXISTS project_id UUID REFERENCES projects(id) ON DELETE CASCADE;

ALTER TABLE insights
  ADD COLUMN IF NOT EXISTS project_id UUID REFERENCES projects(id) ON DELETE CASCADE;

ALTER TABLE insights
  ADD COLUMN IF NOT EXISTS dataset_id UUID REFERENCES datasets(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS evidence_packages_project_created_idx
  ON evidence_packages (project_id, created_at DESC);

CREATE INDEX IF NOT EXISTS insights_project_created_idx
  ON insights (project_id, created_at DESC);
