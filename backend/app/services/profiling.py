import json
import numpy as np
import pandas as pd

def _safe(v):
    if pd.isna(v): return None
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (np.floating,)): return float(v) if np.isfinite(v) else None
    if hasattr(v, "isoformat"): return v.isoformat()
    return str(v) if not isinstance(v, (str, int, float, bool)) else v

def profile_dataframe(df: pd.DataFrame) -> dict:
    rows, cols = df.shape
    missing = int(df.isna().sum().sum())
    profiles = []
    for col in df.columns:
        s = df[col]; nonnull = s.dropna(); numeric = pd.to_numeric(nonnull, errors="coerce")
        is_numeric = len(nonnull) > 0 and numeric.notna().mean() >= 0.9
        item = {"name": str(col), "dtype": str(s.dtype), "inferred_type": "numeric" if is_numeric else ("empty" if len(nonnull)==0 else "categorical"), "null_count": int(s.isna().sum()), "null_pct": round(float(s.isna().mean()*100), 2) if rows else 0, "unique_count": int(s.nunique(dropna=True)), "cardinality": round(float(s.nunique(dropna=True)/max(rows,1)), 4)}
        if is_numeric:
            vals = numeric.dropna().astype(float)
            item.update({"mean": _safe(vals.mean()), "median": _safe(vals.median()), "std": _safe(vals.std()), "min": _safe(vals.min()), "max": _safe(vals.max()), "percentiles": {str(p): _safe(vals.quantile(p)) for p in [.05,.25,.5,.75,.95]}, "frequencies": []})
        else:
            freq = s.astype("string").fillna("<missing>").value_counts().head(12)
            item.update({"mean": None,"median":None,"std":None,"min":None,"max":None,"percentiles":{},"frequencies":[{"value":str(k),"count":int(v)} for k,v in freq.items()]})
        profiles.append(item)
    return {"row_count": int(rows), "column_count": int(cols), "memory_bytes": int(df.memory_usage(index=True, deep=True).sum()), "duplicate_rows": int(df.duplicated().sum()), "missing_cells": missing, "completeness_pct": round((1-missing/max(rows*cols,1))*100, 2), "columns": profiles}
