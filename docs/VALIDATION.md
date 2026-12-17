# Validation protocol
- Raw rows = exact duplicates + conflicting key rows + invalid rows + clean rows. Inspect cleaning_audit.csv.
- All retained primary and composite keys were checked for uniqueness before import.
- Foreign keys and integrity checks were exercised in an in-memory SQLite database; all 11 SELECTs ran and result CSVs are provided.
- Numeric/null policies: no blanket mean/zero imputation; compare matched numerators and denominators. Exact duplicates preserved in rejected files; conflicting keys rejected as a group.
- The SQL scripts target PostgreSQL. Its psql meta-commands and engine-specific execution have not been run here. DAX was authored for Power BI but must be checked in Desktop.
- All data is fictional. The data generator lives in src/generate_raw_data.py.
