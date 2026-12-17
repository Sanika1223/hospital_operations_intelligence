"""Reproduce fictional, de-identified hospital data. No real patient records."""
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/"data/raw"; OUT.mkdir(parents=True,exist_ok=True)
rng=np.random.default_rng(202602)
dates=pd.date_range("2024-01-01","2025-12-31")
hospitals=[("H01","Central City Hospital","Nagpur"),("H02","Westside Medical Centre","Pune"),("H03","Lakeside Hospital","Nashik")]
depts=[("General Medicine",33,5.0,1.0),("Cardiology",24,5.5,1.4),("Orthopedics",23,4.7,1.25),("Neurology",17,5.7,1.5),("Emergency",11,2.3,.85)]
units=[]
for i,(hid,hn,city) in enumerate(hospitals):
    for j,(dept,beds,los,factor) in enumerate(depts):
        units.append((f"{hid}-D{j+1}",hid,hn,city,dept,max(7,beds-3*i),los,factor))
units=pd.DataFrame(units,columns=["department_id","hospital_id","hospital_name","city","department","licensed_beds","los_mean","cost_factor"])
patients=pd.DataFrame({"patient_id":[f"P{i:06}" for i in range(1,13001)],"age_2024":rng.integers(18,91,13000),"sex":rng.choice(["Female","Male","Not stated"],13000,p=[.49,.49,.02]),"residence":rng.choice(["Urban","Rural"],13000,p=[.69,.31])})
rows=[]; prior_end={}; previous_inpatients=[]; bed_occ={}
for day in dates:
    # seasonal/capacity variation, growth in 2025, and weekday mix
    season=1+.15*np.cos((day.dayofyear-15)*2*np.pi/365)+.08*(day.year==2025)
    n=int(rng.poisson(95*season*(.91 if day.weekday()>=5 else 1.04)))
    eligible=[p for p in previous_inpatients if 1 <= (day-p[1]).days <= 30 and prior_end.get(p[0])==p[1]]
    for _ in range(n):
        # Opportunity to select a patient discharged 1–30 days ago for a simulated repeat encounter.
        # Purge old rows periodically; avoid overlapping encounters for a patient.
        if rng.random()<.11 and eligible:
            patient=eligible[int(rng.integers(len(eligible)))][0]
            if prior_end.get(patient,day)>=day: continue
            inpatient=True
        else:
            patient=f"P{int(rng.integers(1,len(patients)+1)):06}"
            for attempt in range(30):
                if patient not in prior_end or prior_end[patient]<day: break
                patient=f"P{int(rng.integers(1,len(patients)+1)):06}"
            if patient in prior_end and prior_end[patient]>=day: continue
            inpatient=rng.random()<.50
        hi=int(rng.choice(3,p=[.42,.34,.24]))
        di=int(rng.choice(5,p=[.29,.20,.18,.13,.20]))
        x=units.iloc[hi*5+di]
        acuity=str(rng.choice(["Routine","Urgent","High"],p=[.58,.30,.12] if di!=4 else [.28,.48,.24]))
        los=max(1,min(17,int(round(rng.gamma(3,x.los_mean/3)+(acuity=="High")*1.6)))) if inpatient else 0
        end=day+pd.Timedelta(days=los)
        typ="Inpatient" if inpatient else "Outpatient"
        if inpatient and end>dates[-1]: continue # Closed encounter cohort; late discharges are not simulated.
        prior_end[patient]=end
        if inpatient: previous_inpatients.append((patient,end))
        # Simulated delays increase at Central and Emergency; no clinical thresholds are implied.
        wait=round(float(np.clip(rng.gamma(2.6,15+5*(hi==0)+9*(di==4))*(.72 if acuity=="High" else 1),2,260)),1)
        payer=str(rng.choice(["Self-pay","Private insurance","Government scheme"],p=[.30,.42,.28]))
        cost=round(float((3500+los*5600 if inpatient else 1000)*x.cost_factor*rng.lognormal(0,.32)),2)
        billed=round(cost*float(rng.uniform(1.05,1.48)),2)
        rows.append((f"E{len(rows)+1:07}",patient,x.department_id,day,end,typ,acuity,payer,wait,cost,billed))
        if inpatient:
            for occday in pd.date_range(day,end-pd.Timedelta(days=1)):
                bed_occ[(x.department_id,occday)]=bed_occ.get((x.department_id,occday),0)+1
    previous_inpatients=[p for p in previous_inpatients if (day-p[1]).days<=30]
enc=pd.DataFrame(rows,columns=["encounter_id","patient_id","department_id","admission_date","discharge_date","encounter_type","acuity","payer","waiting_minutes","treatment_cost_inr","billed_amount_inr"])
snap=[]
for x in units.itertuples():
    for day in dates:
        occupied=bed_occ.get((x.department_id,day),0)
        # Staffed capacity includes flexible surge beds when necessary; licensed capacity is the nominal base.
        staffed=max(occupied,int(x.licensed_beds*rng.uniform(.86,1.01)),1)
        planned=round(staffed*4.7,1)
        worked=round(planned*rng.uniform(.88,1.16),1)
        snap.append((x.department_id,day,staffed,occupied,planned,worked))
cap=pd.DataFrame(snap,columns=["department_id","snapshot_date","staffed_beds","occupied_beds","scheduled_nursing_hours","worked_nursing_hours"])
# Deliberate raw defects and exact duplicates. Source records remain intact.
ix=rng.choice(enc.index,470,replace=False); enc=enc.astype({"admission_date":object,"discharge_date":object,"waiting_minutes":object})
enc.loc[ix[:100],"waiting_minutes"]=None; enc.loc[ix[100:160],"waiting_minutes"]=-5
enc.loc[ix[160:210],"treatment_cost_inr"]=-300
enc.loc[ix[210:250],"discharge_date"]="1900-01-01"
enc.loc[ix[250:280],"patient_id"]="UNKNOWN"
enc.loc[ix[280:330],"admission_date"]="bad_date"
enc.loc[ix[330:410],"payer"]=" private insurance "
enc.loc[ix[410:],"department_id"]="INVALID"
ix=rng.choice(cap.index,95,replace=False)
cap.loc[ix[:35],"occupied_beds"]=cap.loc[ix[:35],"staffed_beds"]+10
cap.loc[ix[35:65],"staffed_beds"]=-1
cap.loc[ix[65:],"worked_nursing_hours"]=np.nan
patients.loc[patients.index[:25],"sex"]=" female "
enc=pd.concat([enc,enc.sample(430,random_state=11)],ignore_index=True).sample(frac=1,random_state=12)
cap=pd.concat([cap,cap.sample(75,random_state=13)],ignore_index=True).sample(frac=1,random_state=14)
for name,df in [("patients",patients),("departments",units.drop(columns=["los_mean","cost_factor"])),("encounters",enc),("daily_capacity",cap)]:
    df.to_csv(OUT/f"{name}.csv",index=False)
print("Raw hospital files:",len(patients),len(units),len(enc),len(cap))
