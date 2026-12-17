"""Auditable cleaning helpers; raw files are never overwritten."""
from pathlib import Path
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/"data/raw"; CLEAN=ROOT/"data/cleaned"; REJECTED=ROOT/"data/rejected"; DOC=ROOT/"docs"
START=pd.Timestamp("2024-01-01"); END=pd.Timestamp("2025-12-31")
for p in (CLEAN,REJECTED,DOC): p.mkdir(parents=True,exist_ok=True)
class Audit:
    def __init__(self): self.rows=[]; self.corrections=[]
    def load(self,name,key):
        df=pd.read_csv(RAW/f"{name}.csv",dtype={k:"string" for k in key})
        n=len(df)
        # Same-key conflicting records are NOT resolved arbitrarily; all conflicting rows are rejected.
        dup=df.duplicated(keep="first")
        exact=df.loc[dup].assign(rejection_reason="Exact duplicate")
        df=df.loc[~dup].copy()
        conflict=df.duplicated(key,keep=False)
        conflicts=df.loc[conflict].assign(rejection_reason="Conflicting key")
        df=df.loc[~conflict].copy()
        return df,{"name":name,"raw":n,"duplicates":len(exact),"conflicts":len(conflicts),"rejects":[exact,conflicts]}
    def reject(self,df,ctx,mask,reason):
        mask=pd.Series(mask,index=df.index).fillna(True)
        if mask.any(): ctx["rejects"].append(df.loc[mask].assign(rejection_reason=reason))
        return df.loc[~mask].copy()
    def changed(self,name,field,rule,count): self.corrections.append(dict(table=name,field=field,rule=rule,affected_rows=int(count)))
    def finish(self,df,ctx,clean_name):
        reject=pd.concat(ctx["rejects"],ignore_index=True)
        reject.to_csv(REJECTED/f'{ctx["name"]}_rejected.csv',index=False)
        business_reject=len(reject)-ctx["duplicates"]-ctx["conflicts"]
        assert ctx["raw"]==len(df)+len(reject)
        self.rows.append(dict(raw_table=ctx["name"],clean_table=clean_name,raw_rows=ctx["raw"],exact_duplicates=ctx["duplicates"],conflicting_key_rows=ctx["conflicts"],invalid_rows=business_reject,clean_rows=len(df)))
        export=df.copy()
        for col in ("date","snapshot_date","opened_date","admission_date","discharge_date","commission_date"):
            if col in export and pd.api.types.is_datetime64_any_dtype(export[col]): export[col]=export[col].dt.strftime("%Y-%m-%d")
        for col in ("module_temp_imputed","daylight_eligible","offline_daylight_hours","low_performance_flag","wait_over_60_flag","readmitted_30d"):
            if col in export: export[col]=export[col].astype("Int64")
        export.to_csv(CLEAN/f"{clean_name}.csv",index=False,date_format="%Y-%m-%d %H:%M:%S")
        return df
    def save(self):
        pd.DataFrame(self.rows).to_csv(DOC/"cleaning_audit.csv",index=False)
        pd.DataFrame(self.corrections).to_csv(DOC/"correction_log.csv",index=False)
def numeric(df,cols):
    for c in cols: df[c]=pd.to_numeric(df[c],errors="coerce")
def dates(df,cols):
    for c in cols: df[c]=pd.to_datetime(df[c],errors="coerce",format="mixed")
def normalize(df,audit,table,col,mapping):
    old=df[col].copy()
    df[col]=df[col].astype("string").str.strip().str.casefold().map(mapping)
    audit.changed(table,col,"Trim and map approved category values",(old.fillna("").astype(str)!=df[col].fillna("").astype(str)).sum())
def calendar():
    d=pd.DataFrame({"date":pd.date_range(START,END)})
    d["year"]=d.date.dt.year; d["month_number"]=d.date.dt.month
    d["month_name"]=d.date.dt.strftime("%b"); d["year_month"]=d.date.dt.strftime("%Y-%m")
    d["quarter"]="Q"+d.date.dt.quarter.astype(str); d["weekday"]=d.date.dt.day_name()
    d.to_csv(CLEAN/"dim_date.csv",index=False,date_format="%Y-%m-%d")
    return d
