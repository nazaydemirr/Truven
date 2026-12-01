ALTER TABLE exports DROP CONSTRAINT IF EXISTS exports_export_type_check;
ALTER TABLE exports ADD CONSTRAINT exports_export_type_check CHECK (export_type IN ('CSV', 'XLSX', 'PDF', 'ZIP'));
