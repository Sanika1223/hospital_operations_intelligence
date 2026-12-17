-- Run from project root in psql (NOT the pgAdmin query editor).
SET search_path TO hospital;
BEGIN;
-- Rerunning replaces only this project's tables.
TRUNCATE fact_capacity, fact_encounter, dim_department, dim_patient, dim_date;
\copy dim_date FROM 'data/cleaned/dim_date.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8', NULL '')
\copy dim_patient FROM 'data/cleaned/dim_patient.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8', NULL '')
\copy dim_department FROM 'data/cleaned/dim_department.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8', NULL '')
\copy fact_encounter FROM 'data/cleaned/fact_encounter.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8', NULL '')
\copy fact_capacity FROM 'data/cleaned/fact_capacity.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8', NULL '')
COMMIT;
ANALYZE;
