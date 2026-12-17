"""Stage 1: clean synthetic administrative data and derive readmission cohorts."""
from common import *

def clean_dimensions(a):
    p,c=a.load("patients",["patient_id"]); numeric(p,["age_2024"])
    normalize(p,a,"patients","sex",{"female":"Female","male":"Male","not stated":"Not stated"})
    p=a.reject(p,c,p.patient_id.isna()|~p.age_2024.between(18,100)|p.sex.isna()|~p.residence.isin(["Urban","Rural"]),"Invalid patient dimension")
    p["age_band_2024"]=pd.cut(p.age_2024,bins=[17,29,44,59,74,100],labels=["18–29","30–44","45–59","60–74","75+"]).astype(str)
    p=a.finish(p.sort_values("patient_id"),c,"dim_patient")
    d,c=a.load("departments",["department_id"]); numeric(d,["licensed_beds"])
    d=a.reject(d,c,d[["department_id","hospital_id","hospital_name","city","department"]].isna().any(axis=1)|~d.licensed_beds.gt(0),"Invalid department dimension")
    d=a.finish(d.sort_values("department_id"),c,"dim_department")
    return p,d

def clean_encounters(a,p,d):
    e,c=a.load("encounters",["encounter_id"])
    dates(e,["admission_date","discharge_date"]); numeric(e,["waiting_minutes","treatment_cost_inr","billed_amount_inr"])
    normalize(e,a,"encounters","payer",{"self-pay":"Self-pay","private insurance":"Private insurance","government scheme":"Government scheme"})
    e=a.reject(e,c,e.encounter_id.isna()|~e.patient_id.isin(p.patient_id)|~e.department_id.isin(d.department_id)|~e.admission_date.between(START,END)|~e.discharge_date.between(START,END)|e.discharge_date.lt(e.admission_date)|~e.encounter_type.isin(["Inpatient","Outpatient"])|e.payer.isna()|~e.acuity.isin(["Routine","Urgent","High"]),"Invalid key, date or category")
    e["length_of_stay_days"]=(e.discharge_date-e.admission_date).dt.days
    e=a.reject(e,c,((e.encounter_type=="Inpatient")&(e.length_of_stay_days<1))|((e.encounter_type=="Outpatient")&(e.length_of_stay_days!=0)),"Invalid length of stay")
    for field in ["waiting_minutes","treatment_cost_inr","billed_amount_inr"]:
        valid=e[field].ge(0)
        if field=="waiting_minutes": valid=valid&e[field].le(720)
        a.changed("encounters",field,"Retain encounter; set missing/invalid measure to null (no imputation)",(~valid).sum())
        e.loc[~valid,field]=np.nan
    e["wait_observed"]=e.waiting_minutes.notna().astype(int)
    e["wait_over_60_flag"]=np.where(e.wait_observed.eq(1),(e.waiting_minutes>60).astype(int),np.nan)
    e["financial_matched"]=e[["treatment_cost_inr","billed_amount_inr"]].notna().all(axis=1).astype(int)
    e["billed_less_cost_inr"]=(e.billed_amount_inr-e.treatment_cost_inr).where(e.financial_matched.eq(1)).round(2)
    # Use a full 30-day follow-up after discharge. Next inpatient encounter in network, irrespective of payer/department.
    inp=e.loc[e.encounter_type.eq("Inpatient")].sort_values(["patient_id","admission_date","encounter_id"]).copy()
    inp["next_inpatient_admission"]=inp.groupby("patient_id").admission_date.shift(-1)
    gap=(inp.next_inpatient_admission-inp.discharge_date).dt.days
    eligible=inp.discharge_date.le(END-pd.Timedelta(days=30))
    e["readmit_eligible"]=0; e.loc[inp.index,"readmit_eligible"]=eligible.astype(int)
    e["readmitted_30d"]=np.nan; e.loc[inp.index[eligible],"readmitted_30d"]=gap.loc[eligible].between(1,30).astype(int)
    return a.finish(e.sort_values("encounter_id"),c,"fact_encounter")

def clean_capacity(a,d):
    s,c=a.load("daily_capacity",["department_id","snapshot_date"])
    dates(s,["snapshot_date"]); numeric(s,["staffed_beds","occupied_beds","scheduled_nursing_hours","worked_nursing_hours"])
    s=a.reject(s,c,~s.department_id.isin(d.department_id)|~s.snapshot_date.between(START,END)|~s.staffed_beds.gt(0)|~s.occupied_beds.ge(0)|s.occupied_beds.gt(s.staffed_beds),"Invalid department, date or bed counts")
    observed=s.scheduled_nursing_hours.gt(0)&s.worked_nursing_hours.ge(0)
    a.changed("daily_capacity","nursing_hours","Retain bed snapshot; null invalid worked/scheduled comparison",(~observed).sum())
    s["staff_hours_matched"]=observed.astype(int)
    s["matched_scheduled_hours"]=s.scheduled_nursing_hours.where(observed)
    s["matched_worked_hours"]=s.worked_nursing_hours.where(observed)
    s["available_beds"]=s.staffed_beds-s.occupied_beds
    return a.finish(s.sort_values(["department_id","snapshot_date"]),c,"fact_capacity")

def validate(p,d,e,s):
    assert p.patient_id.is_unique and d.department_id.is_unique and e.encounter_id.is_unique
    assert not s.duplicated(["department_id","snapshot_date"]).any()
    assert e.patient_id.isin(p.patient_id).all() and e.department_id.isin(d.department_id).all() and s.department_id.isin(d.department_id).all()
    assert e.length_of_stay_days.ge(0).all() and s.occupied_beds.le(s.staffed_beds).all()
    assert (e.readmitted_30d.notna()==e.readmit_eligible.eq(1)).all()
    assert e.readmitted_30d.dropna().isin([0,1]).all()
    # Check dates for overlapping inpatient stays.
    i=e[e.encounter_type.eq("Inpatient")].sort_values(["patient_id","admission_date"])
    assert (i.groupby("patient_id").discharge_date.shift().le(i.admission_date)|i.groupby("patient_id").discharge_date.shift().isna()).all()
    summary={"encounters":len(e),"inpatient_admissions":int(e.encounter_type.eq("Inpatient").sum()),"distinct_patients":e.patient_id.nunique(),"avg_wait_minutes":round(e.waiting_minutes.mean(),3),"wait_observed_pct":round(100*e.wait_observed.mean(),3),"avg_inpatient_los_days":round(i.length_of_stay_days.mean(),3),"eligible_inpatient_encounters":int(e.readmit_eligible.sum()),"readmissions_30d":int(e.readmitted_30d.sum()),"readmission_pct":round(100*e.readmitted_30d.sum()/e.readmit_eligible.sum(),3),"bed_occupancy_pct":round(100*s.occupied_beds.sum()/s.staffed_beds.sum(),3),"snapshot_coverage_pct":round(100*len(s)/(len(d)*len(pd.date_range(START,END))),3),"billed_inr":round(e.billed_amount_inr.sum(),2),"observed_cost_inr":round(e.treatment_cost_inr.sum(),2),"labor_to_schedule_pct":round(100*s.matched_worked_hours.sum()/s.matched_scheduled_hours.sum(),3)}
    pd.Series(summary).to_json(DOC/"validation_summary.json",indent=2)
    return summary
def run():
    a=Audit(); p,d=clean_dimensions(a); e=clean_encounters(a,p,d); s=clean_capacity(a,d); calendar(); a.save(); print(validate(p,d,e,s))
if __name__=="__main__": run()
