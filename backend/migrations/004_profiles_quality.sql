CREATE TABLE data_profiles (
  id UUID PRIMARY KEY,
  dataset_version_id UUID NOT NULL UNIQUE REFERENCES dataset_versions(id) ON DELETE CASCADE,
  profile JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE quality_issues (
  id UUID PRIMARY KEY,
  dataset_version_id UUID NOT NULL REFERENCES dataset_versions(id) ON DELETE CASCADE,
  row_number BIGINT,
  column_name TEXT,
  issue_type TEXT NOT NULL,
  recommended_action TEXT NOT NULL,
  reason_code TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX quality_issues_version_idx ON quality_issues (dataset_version_id, reason_code);
