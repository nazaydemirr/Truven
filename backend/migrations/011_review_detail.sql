ALTER TABLE review_items ADD COLUMN detail JSONB NOT NULL DEFAULT '{}'::jsonb;
