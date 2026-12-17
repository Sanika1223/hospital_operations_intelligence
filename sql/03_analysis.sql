SET search_path TO hospital;

-- Q01: Executive encounter KPIs
SELECT COUNT(*) AS encounters,COUNT(DISTINCT patient_id) AS patients,
 SUM(CASE WHEN encounter_type='Inpatient' THEN 1 ELSE 0 END) AS inpatient_admissions,
 ROUND(AVG(waiting_minutes),3) AS avg_wait_minutes,
 ROUND(AVG(CASE WHEN encounter_type='Inpatient' THEN length_of_stay_days END),3) AS inpatient_los_days,
 SUM(readmit_eligible) AS eligible_index_encounters,SUM(readmitted_30d) AS readmissions,
 ROUND(100.0*SUM(readmitted_30d)/NULLIF(SUM(readmit_eligible),0),3) AS readmission_pct
FROM fact_encounter;

-- Q02: Monthly patient flow and wait
SELECT d.year_month,COUNT(*) AS encounters,
 SUM(CASE WHEN e.encounter_type='Inpatient' THEN 1 ELSE 0 END) AS inpatient_admissions,
 ROUND(AVG(e.waiting_minutes),2) AS mean_wait_minutes
FROM fact_encounter e JOIN dim_date d ON d.date=e.admission_date GROUP BY d.year_month ORDER BY d.year_month;

-- Q03: Bed utilization (weighted by available staffed bed-days)
SELECT u.hospital_name,u.department,
 SUM(c.occupied_beds) AS occupied_bed_days,SUM(c.staffed_beds) AS staffed_bed_days,
 ROUND(100.0*SUM(c.occupied_beds)/NULLIF(SUM(c.staffed_beds),0),2) AS occupancy_pct
FROM fact_capacity c JOIN dim_department u USING(department_id) GROUP BY u.hospital_name,u.department ORDER BY occupancy_pct DESC;

-- Q04: Monthly bed utilization and nursing schedule comparison
SELECT d.year_month,
 ROUND(100.0*SUM(c.occupied_beds)/NULLIF(SUM(c.staffed_beds),0),2) AS occupancy_pct,
 ROUND(100.0*SUM(c.matched_worked_hours)/NULLIF(SUM(c.matched_scheduled_hours),0),2) AS nursing_schedule_pct
FROM fact_capacity c JOIN dim_date d ON d.date=c.snapshot_date GROUP BY d.year_month ORDER BY d.year_month;

-- Q05: Department wait ranking with minimum observed sample
WITH waits AS (
 SELECT u.hospital_name,u.department,COUNT(e.waiting_minutes) AS observed,AVG(e.waiting_minutes) AS mean_wait,
 100.0*SUM(e.wait_over_60_flag)/NULLIF(SUM(e.wait_observed),0) AS over_60_pct
 FROM fact_encounter e JOIN dim_department u USING(department_id) GROUP BY u.hospital_name,u.department HAVING COUNT(e.waiting_minutes)>=100
) SELECT hospital_name,department,observed,ROUND(mean_wait,2) AS mean_wait_minutes,ROUND(over_60_pct,2) AS wait_over_60_pct,
 DENSE_RANK() OVER(PARTITION BY hospital_name ORDER BY mean_wait DESC) AS wait_rank FROM waits ORDER BY hospital_name,wait_rank;

-- Q06: Readmission by age band (eligible inpatient index encounters only)
SELECT p.age_band_2024,SUM(e.readmit_eligible) AS eligible,SUM(e.readmitted_30d) AS readmitted,
 ROUND(100.0*SUM(e.readmitted_30d)/NULLIF(SUM(e.readmit_eligible),0),2) AS readmission_pct
FROM fact_encounter e JOIN dim_patient p USING(patient_id) WHERE e.readmit_eligible=1 GROUP BY p.age_band_2024 ORDER BY readmission_pct DESC;

-- Q07: Readmission by department and acuity
SELECT u.department,e.acuity,SUM(e.readmit_eligible) AS eligible,SUM(e.readmitted_30d) AS readmissions,
 ROUND(100.0*SUM(e.readmitted_30d)/NULLIF(SUM(e.readmit_eligible),0),2) AS readmission_pct
FROM fact_encounter e JOIN dim_department u USING(department_id) WHERE e.readmit_eligible=1 GROUP BY u.department,e.acuity ORDER BY readmission_pct DESC;

-- Q08: Billing and measured treatment costs by payer
SELECT payer,COUNT(*) AS encounters,SUM(financial_matched) AS matched_financial_encounters,
 ROUND(SUM(billed_amount_inr),2) AS billed_inr,ROUND(SUM(treatment_cost_inr),2) AS measured_cost_inr,
 ROUND(SUM(billed_less_cost_inr),2) AS billed_less_cost_matched_inr FROM fact_encounter GROUP BY payer ORDER BY billed_inr DESC;

-- Q09: Rolling 7-day admissions vs same-day discharges (date spine)
WITH admissions AS (
 SELECT admission_date AS dt, COUNT(*) AS admissions FROM fact_encounter WHERE encounter_type='Inpatient' GROUP BY admission_date
), discharges AS (
 SELECT discharge_date AS dt,COUNT(*) AS discharges FROM fact_encounter WHERE encounter_type='Inpatient' GROUP BY discharge_date
), daily AS (
 SELECT d.date,COALESCE(a.admissions,0) AS admissions,COALESCE(b.discharges,0) AS discharges
 FROM dim_date d LEFT JOIN admissions a ON a.dt=d.date LEFT JOIN discharges b ON b.dt=d.date
) SELECT date,admissions,discharges,ROUND(AVG(admissions) OVER(ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW),2) AS rolling_admissions
FROM daily ORDER BY date;

-- Q10: Identify departments with sustained occupancy and long waits (aggregate before join)
WITH cap AS (
 SELECT department_id,100.0*SUM(occupied_beds)/NULLIF(SUM(staffed_beds),0) AS occupancy_pct FROM fact_capacity GROUP BY department_id
), flow AS (
 SELECT department_id,AVG(waiting_minutes) AS avg_wait,SUM(wait_observed) AS wait_observations FROM fact_encounter GROUP BY department_id
) SELECT u.hospital_name,u.department,ROUND(c.occupancy_pct,2) AS occupancy_pct,
 ROUND(f.avg_wait,2) AS wait_minutes,f.wait_observations
FROM dim_department u JOIN cap c USING(department_id) JOIN flow f USING(department_id)
ORDER BY c.occupancy_pct DESC,f.avg_wait DESC;

-- Q11: Snapshot and financial coverage
SELECT COUNT(*) AS snapshot_rows,ROUND(100.0*COUNT(*)/NULLIF((SELECT COUNT(*) FROM dim_department)*(SELECT COUNT(*) FROM dim_date),0),3) AS snapshot_coverage_pct,
 ROUND(100.0*SUM(staff_hours_matched)/NULLIF(COUNT(*),0),3) AS staff_hours_coverage_pct,
 (SELECT ROUND(100.0*SUM(financial_matched)/NULLIF(COUNT(*),0),3) FROM fact_encounter) AS financial_coverage_pct FROM fact_capacity;
