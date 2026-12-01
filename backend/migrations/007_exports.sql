CREATE TABLE exports (
  id UUID PRIMARY KEY,
  workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  export_type TEXT NOT NULL CHECK (export_type IN ('CSV', 'XLSX', 'PDF')),
  state TEXT NOT NULL CHECK (state IN ('QUEUED', 'COMPLETED', 'FAILED')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX exports_project_created_idx ON exports (project_id, created_at DESC);
