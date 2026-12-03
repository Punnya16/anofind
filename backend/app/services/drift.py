import numpy as np
import pandas as pd

def compare_frames(reference: pd.DataFrame,current: pd.DataFrame, threshold=.1):
    from scipy.stats import ks_2samp
    items=[]; schema={"added":sorted(set(current.columns)-set(reference.columns)),"removed":sorted(set(reference.columns)-set(current.columns))}
    for col in sorted(set(reference.columns)&set(current.columns)):
        a,b=reference[col].dropna(),current[col].dropna(); result={"column":str(col),"reference_missing_pct":float(reference[col].isna().mean()*100),"current_missing_pct":float(current[col].isna().mean()*100)}
        an=pd.to_numeric(a,errors="coerce"); bn=pd.to_numeric(b,errors="coerce")
        if len(an)>0 and len(bn)>0 and an.notna().mean()>.9 and bn.notna().mean()>.9:
            stat,p=ks_2samp(an.dropna(),bn.dropna()); result.update({"kind":"numeric","test":"kolmogorov_smirnov","statistic":float(stat),"p_value":float(p),"effect_size":float(stat),"drifted":bool(stat>=threshold and p<.05)})
        else:
            ac=a.astype(str).value_counts(normalize=True); bc=b.astype(str).value_counts(normalize=True); cats=sorted(set(ac.index)|set(bc.index)); pa=np.array([ac.get(c,0) for c in cats]); pb=np.array([bc.get(c,0) for c in cats]); eps=1e-9; m=(pa+pb)/2; js=float(.5*np.sum(pa*np.log((pa+eps)/(m+eps)))+.5*np.sum(pb*np.log((pb+eps)/(m+eps))))
            result.update({"kind":"categorical","test":"jensen_shannon_divergence","statistic":None,"p_value":None,"effect_size":js,"drifted":js>=threshold})
        result["missingness_shift_pct"]=abs(result["reference_missing_pct"]-result["current_missing_pct"])
        if result["missingness_shift_pct"]>=threshold*100: result["drifted"]=True
        items.append(result)
    return {"schema_changes":schema,"columns":items,"drifted_columns":[x["column"] for x in items if x["drifted"]],"threshold":threshold,"note":"Statistical drift is evidence of distribution change, not proof of a harmful data defect."}
