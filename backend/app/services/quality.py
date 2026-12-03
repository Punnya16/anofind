from datetime import datetime, timezone, timedelta
import pandas as pd

DEFAULT_RULES=[{"name":"Completeness","type":"not_null","column":"*","weight":.4},{"name":"Duplicate rows","type":"no_duplicates","column":"*","weight":.25},{"name":"Valid email","type":"email","column":"email","weight":.2},{"name":"Non-negative values","type":"min","column":"*","value":0,"weight":.15}]
SUPPORTED_RULES={"not_null","no_duplicates","unique","min","max","range","string_length","regex","email","valid_date","freshness","allowed_values","referential_integrity","consistency_equals"}

def validate(df: pd.DataFrame, rules: list[dict] | None = None):
    results=[]
    for rule in (DEFAULT_RULES if rules is None else rules):
        col=rule.get("column","*"); typ=rule.get("type"); applicable=True; mask=pd.Series(False,index=df.index)
        if typ=="no_duplicates": mask=df.duplicated(keep=False)
        elif typ=="not_null": mask=df[col].isna() if col!="*" and col in df.columns else (df.isna().any(axis=1) if col=="*" else mask)
        elif col=="*" and typ not in {"min","max","range"}: applicable=False
        elif col not in df.columns and col!="*": applicable=False
        elif typ=="unique": mask=df[col].duplicated(keep=False)
        elif typ=="email": mask=~df[col].astype("string").str.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$",na=False)
        elif typ=="valid_date": mask=pd.to_datetime(df[col],errors="coerce",utc=True).isna()
        elif typ=="freshness":
            dates=pd.to_datetime(df[col],errors="coerce",utc=True); max_age=max(0,float(rule.get("max_age_days",1)))
            cutoff=pd.Timestamp(datetime.now(timezone.utc)-timedelta(days=max_age)); mask=dates.isna()|(dates<cutoff)
        elif typ=="string_length":
            lengths=df[col].astype("string").str.len(); mask=lengths.isna()
            if "min_length" in rule: mask|=lengths<float(rule["min_length"])
            if "max_length" in rule: mask|=lengths>float(rule["max_length"])
        elif typ in ("min","max","range"):
            cols=list(df.select_dtypes(include="number").columns) if col=="*" else [col]
            if not cols: applicable=False
            else:
                columns=[]
                for name in cols:
                    values=pd.to_numeric(df[name],errors="coerce"); failed=values.isna()
                    if typ in ("min","range"): failed|=values<float(rule.get("value",rule.get("min",0)))
                    if typ in ("max","range"): failed|=values>float(rule.get("max",rule.get("value",0)))
                    columns.append(failed)
                mask=pd.concat(columns,axis=1).any(axis=1)
        elif typ in ("allowed_values","referential_integrity"): mask=~df[col].isin(rule.get("values",[]))
        elif typ=="regex": mask=~df[col].astype("string").str.match(rule.get("pattern",".*"),na=False)
        elif typ=="consistency_equals":
            other=rule.get("other_column")
            if other not in df.columns: applicable=False
            else: mask=df[col].astype("string")!=df[other].astype("string")
        else: applicable=False
        failed=int(mask.sum()) if applicable else 0; total=len(df) if applicable else 0
        results.append({"name":rule.get("name",typ),"type":typ,"column":col,"applicable":applicable,"passed":failed==0 if applicable else False,"failed_count":failed,"total_count":total,"failed_rows":[int(i) for i in df.index[mask][:100]],"weight":max(0.0,float(rule.get("weight",1)))})
    active=[r for r in results if r["applicable"]]; denom=sum(r["weight"] for r in active) or 1
    score=round(100*sum(r["weight"]*(1-r["failed_count"]/max(r["total_count"],1)) for r in active)/denom,2)
    return results, score
