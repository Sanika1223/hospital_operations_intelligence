CREATE SCHEMA IF NOT EXISTS hospital;
SET search_path TO hospital;

CREATE TABLE IF NOT EXISTS dim_date (
 date DATE PRIMARY KEY, year INTEGER NOT NULL, month_number INTEGER NOT NULL CHECK(month_number BETWEEN 1 AND 12),
 month_name TEXT NOT NULL, year_month TEXT NOT NULL, quarter TEXT NOT NULL, weekday TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_department (
 department_id TEXT PRIMARY KEY, hospital_id TEXT NOT NULL, hospital_name TEXT NOT NULL,
 city TEXT NOT NULL, department TEXT NOT NULL, licensed_beds INTEGER NOT NULL CHECK(licensed_beds>0)
);
CREATE TABLE IF NOT EXISTS dim_patient (
 patient_id TEXT PRIMARY KEY, age_2024 INTEGER NOT NULL CHECK(age_2024 BETWEEN 18 AND 100),
 sex TEXT NOT NULL, residence TEXT NOT NULL, age_band_2024 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fact_encounter (
 encounter_id TEXT PRIMARY KEY, patient_id TEXT NOT NULL REFERENCES dim_patient(patient_id),
 department_id TEXT NOT NULL REFERENCES dim_department(department_id),
 admission_date DATE NOT NULL REFERENCES dim_date(date), discharge_date DATE NOT NULL REFERENCES dim_date(date),
 encounter_type TEXT NOT NULL CHECK(encounter_type IN ('Inpatient','Outpatient')),
 acuity TEXT NOT NULL, payer TEXT NOT NULL, waiting_minutes NUMERIC CHECK(waiting_minutes>=0),
 treatment_cost_inr NUMERIC CHECK(treatment_cost_inr>=0), billed_amount_inr NUMERIC CHECK(billed_amount_inr>=0),
 length_of_stay_days INTEGER NOT NULL CHECK(length_of_stay_days>=0), wait_observed SMALLINT NOT NULL CHECK(wait_observed IN (0,1)),
 wait_over_60_flag SMALLINT, financial_matched SMALLINT NOT NULL CHECK(financial_matched IN (0,1)),
 billed_less_cost_inr NUMERIC, readmit_eligible SMALLINT NOT NULL CHECK(readmit_eligible IN (0,1)),
 readmitted_30d SMALLINT CHECK(readmitted_30d IN (0,1)), CHECK(discharge_date>=admission_date),
 CHECK((readmit_eligible=0 AND readmitted_30d IS NULL) OR (readmit_eligible=1 AND readmitted_30d IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS fact_capacity (
 department_id TEXT NOT NULL REFERENCES dim_department(department_id), snapshot_date DATE NOT NULL REFERENCES dim_date(date),
 staffed_beds INTEGER NOT NULL CHECK(staffed_beds>0), occupied_beds INTEGER NOT NULL CHECK(occupied_beds>=0),
 scheduled_nursing_hours NUMERIC, worked_nursing_hours NUMERIC, staff_hours_matched SMALLINT NOT NULL CHECK(staff_hours_matched IN(0,1)),
 matched_scheduled_hours NUMERIC, matched_worked_hours NUMERIC,
 available_beds INTEGER NOT NULL CHECK(available_beds>=0), PRIMARY KEY(department_id,snapshot_date),
 CHECK(occupied_beds<=staffed_beds), CHECK(available_beds=staffed_beds-occupied_beds)
);
CREATE INDEX IF NOT EXISTS hospital_admission_date_idx ON fact_encounter(admission_date);
CREATE INDEX IF NOT EXISTS hospital_discharge_date_idx ON fact_encounter(discharge_date);
CREATE INDEX IF NOT EXISTS hospital_patient_idx ON fact_encounter(patient_id);
CREATE INDEX IF NOT EXISTS hospital_capacity_date_idx ON fact_capacity(snapshot_date);
