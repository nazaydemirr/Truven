-- A permanently deleted project must not leave its uploaded datasets available
-- outside the project scope. Dataset versions and their dependent records cascade
-- from the dataset row.
ALTER TABLE datasets DROP CONSTRAINT IF EXISTS datasets_project_id_fkey;
ALTER TABLE datasets
  ADD CONSTRAINT datasets_project_id_fkey
  FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE;
