import numpy as np
import pandas as pd

def statistical_anomalies(df: pd.DataFrame, method="iqr", threshold=3.0):
    numeric = df.select_dtypes(include="number")
    found=[]
    for col in numeric:
        values=numeric[col].astype(float); med=values.median(); mad=(values-med).abs().median()
        if method in ("zscore","modified_zscore"):
            score=(values-values.mean())/(values.std(ddof=0) or 1) if method=="zscore" else 0.6745*(values-med)/(mad or 1)
            mask=score.abs()>threshold
        else:
            q1,q3=values.quantile(.25),values.quantile(.75); spread=q3-q1
            lo,hi=q1-1.5*spread,q3+1.5*spread; score=np.where(values<lo,(values-lo)/(spread or 1),np.where(values>hi,(values-hi)/(spread or 1),0)); mask=(values<lo)|(values>hi)
        for i in values.index[mask.fillna(False) if hasattr(mask,"fillna") else mask]:
            found.append({"row_index":int(i),"column":str(col),"value":float(values.loc[i]),"method":method,"score":float(abs(score.loc[i]) if hasattr(score,"loc") else abs(score[list(values.index).index(i)])),"severity":"critical" if abs(float(score.loc[i]) if hasattr(score,"loc") else float(score[list(values.index).index(i)]))>5 else "warning","explanation":f"{col} is outside the {method} threshold."})
    return found

def ml_anomalies(df: pd.DataFrame, method="isolation_forest", contamination=.05, neighbors=20):
    # Keep the API's common statistical path light; import sklearn only for ML runs.
    from sklearn.ensemble import IsolationForest
    from sklearn.neighbors import LocalOutlierFactor
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import RobustScaler
    numeric=df.select_dtypes(include="number")
    if len(numeric.columns)==0: return []
    if len(df)<3: return []
    x=SimpleImputer(strategy="median",keep_empty_features=True).fit_transform(numeric)
    x=RobustScaler().fit_transform(x)
    contamination=float(np.clip(contamination,.001,.5))
    if method=="isolation_forest":
        model=IsolationForest(contamination=contamination, random_state=42, n_estimators=150); labels=model.fit_predict(x); scores=-model.score_samples(x)
    elif method=="lof":
        k=max(2,min(int(neighbors),len(df)-1)); model=LocalOutlierFactor(n_neighbors=k, contamination=contamination); labels=model.fit_predict(x); scores=-model.negative_outlier_factor_
    else: raise ValueError("method must be isolation_forest or lof")
    output=[]
    for i in np.where(labels==-1)[0]:
        vals=numeric.iloc[i].to_dict(); med=numeric.median(); deviation=((numeric.iloc[i]-med)/(numeric.std().replace(0,1))).abs().sort_values(ascending=False)
        output.append({"row_index":int(numeric.index[i]),"method":method,"score":float(scores[i]),"severity":"critical" if scores[i]>1.5 else "warning","affected_columns":[str(c) for c in deviation.head(3).index],"values":{str(k): (None if pd.isna(v) else float(v)) for k,v in vals.items()},"explanation":f"{method.replace('_',' ').title()} ranked this row as unusual among the selected numeric features."})
    return output
