ALTER TABLE review_items
  ADD COLUMN project_id UUID REFERENCES projects(id) ON DELETE CASCADE;

CREATE INDEX review_items_project_state_idx ON review_items (project_id, state, created_at DESC);
