# Power BI build guide

## 1. Import and model

- Complete Python cleaning and the PostgreSQL step. In Power BI Desktop, select **Get data → PostgreSQL database**, use `127.0.0.1:5432` and the database below, choose Import mode, authenticate with your own database credentials, and select only the listed tables.
- If PostgreSQL connectivity is unavailable, import the listed CSVs in data/cleaned individually using Text/CSV. Rename all imported queries to match the exact table names (no schema prefix). Both paths use the same cleaned data.
- Set IDs/categories/year_month to Text; date columns to Date (not Date/Time); timestamp and event opening/closing timestamps to Date/Time; flags/hour/counts to Whole Number; energy, temperatures, money, wait and duration to Decimal Number. Keep blank fields null.
- Turn off automatic date/time for this model; mark dim_date as a date table on dim_date[date]. Sort month_name by month_number. year_month is already lexicographically chronological.
- In Model view, create only the listed relationships. Every relationship is one-to-many, from dimension to fact, single-direction. Do NOT join facts to each other.
- Add each measure in measures.dax individually using New measure (do not paste the whole file as one measure). Set percentage measures to Percentage with 1 or 2 decimals; MWh, INR, minutes, hours and counts to appropriate units. Leave undefined DIVIDE results blank.
- Import theme.json (Design → Import theme in current builds; older layouts may use View → Themes → Browse for themes). Set each page to 16:9 widescreen; design on a 1440 × 810 canvas. Use a pale background, white visual cards, 12–16 px gutters, clear titles, one accent for comparisons and red only for exceptions. See dashboard_preview.html for an illustrative reference from the cleaned data, not an actual PBIX.
- For each page, place title and subtitle on top, slicers below, five KPI cards, a wide trend and compact comparison, then a bottom detail strip. Use synced date and site/department slicers only where meaningful.

Database: **hospital_analytics**. Import hospital.dim_date, hospital.dim_patient, hospital.dim_department, hospital.fact_encounter, hospital.fact_capacity.
| One side | Many side | Active |
|---|---|---|
| dim_date[date] | fact_encounter[admission_date] | Yes |
| dim_date[date] | fact_encounter[discharge_date] | No (used by Inpatient Discharges) |
| dim_date[date] | fact_capacity[snapshot_date] | Yes |
| dim_department[department_id] | fact_encounter[department_id] | Yes |
| dim_department[department_id] | fact_capacity[department_id] | Yes |
| dim_patient[patient_id] | fact_encounter[patient_id] | Yes |

## 2. Page 1 — Hospital operations overview
Slicers: dim_date[date], dim_department[hospital_name], dim_department[department].
Cards: Encounters, Inpatient Admissions, Average Wait Minutes, Bed Occupancy Rate, Average Inpatient LOS.
| Visual | Field mapping |
|---|---|
| Line chart | X dim_date[year_month]; Y Inpatient Admissions, Inpatient Discharges |
| Bar chart | Y dim_department[department]; X Bed Occupancy Rate; tooltip Staffed Bed Days |
| Matrix | Rows dim_department[hospital_name], department; values Encounters, Average Wait Minutes, Bed Occupancy Rate, Wait Over 60 Minutes Rate |
| Card | Snapshot Coverage (date and site/department filter only) |

## 3. Page 2 — Patient flow and repeat admissions
Slicers: shared date/hospital/department; add encounter-only payer and dim_patient[age_band_2024].
Cards: Patients, Average Wait Minutes, Wait Over 60 Minutes Rate, Eligible Readmission Encounters, Readmission Rate.
| Visual | Field mapping |
|---|---|
| Bar | Y dim_department[department]; X Average Wait Minutes; tooltip Observed Wait Encounters |
| Clustered column | X dim_patient[age_band_2024]; Y Readmission Rate; tooltips Eligible Readmission Encounters, Readmitted Within 30d |
| Line chart | X dim_date[year_month]; Y Average Wait Minutes |
| Matrix | Rows dim_department[department]; columns fact_encounter[acuity]; values Readmission Rate, Eligible Readmission Encounters |
| Detail | Encounter type, payer, encounter count, Average Inpatient LOS |

Suppress or visually flag small denominators if extending this to real data. Readmission is an observed, synthetic network rate, not an outcome-quality judgment.

## 4. Page 3 — Capacity, staffing and cost
Only shared date/hospital/department slicers. Cards: Bed Occupancy Rate, Nursing Schedule Ratio, Billed INR, Observed Treatment Cost INR, Financial Coverage.
| Visual | Field mapping |
|---|---|
| Line chart | X dim_date[year_month]; Y Bed Occupancy Rate, Nursing Schedule Ratio (format as %) |
| Clustered bar | Y dim_department[department]; X Staffed Bed Days, Occupied Bed Days |
| Bar chart | Y fact_encounter[payer]; X Billed INR, Observed Treatment Cost INR; tooltip Financial Coverage |
| Matrix | Rows dim_department[hospital_name], department; values Bed Occupancy Rate, Nursing Schedule Ratio, Average Wait Minutes, Billed Less Cost INR (Matched) |

Patient, age and payer fields do not filter capacity. Keep them off this page's slicers; turn off payer-chart interaction with capacity and mixed-fact visuals. Billed less cost is not profit.

## 5. Reconcile before publishing
Clear all slicers. Compare with docs/validation_summary.json and SQL Q01/Q11: 72,520 encounters, 40,046 inpatient admissions, 46.867 min average observed wait, 90.659% bed occupancy, 28.966% readmission (38,096 eligible), 99.407% snapshot coverage. Select one facility and verify occupancy against Q03. Test the inactive discharge-date relationship through the discharge chart. Save as Hospital_Operations_Intelligence.pbix.

## Official documentation
- [PostgreSQL connector](https://learn.microsoft.com/en-us/power-query/connectors/postgresql)
- [Import custom report themes](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-report-themes)
