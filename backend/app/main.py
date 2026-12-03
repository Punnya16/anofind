from pathlib import Path
import json, time, logging
from datetime import datetime, timedelta, timezone
import pandas as pd
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select
from .core.config import APP_NAME, DATA_DIR, CORS_ORIGINS, GEMINI_API_KEY, QUALITY_ALERT_THRESHOLD, CRITICAL_QUALITY_THRESHOLD
from .db.database import Base, engine, get_db
from .db.migrate import migrate_legacy_auth_schema
from .db.models import Dataset, AnalysisRun, Alert, TransformationHistory, DatasetVersion, DriftAnalysis, ValidationRule, AuditLog, AnomalyFinding, AIExplanation, ColumnProfile, ValidationResult, CleaningRecommendation
from .services.dataio import read_frame, save_upload
from .services.profiling import profile_dataframe
from .services.quality import validate, SUPPORTED_RULES
from .services.detection import statistical_anomalies, ml_anomalies
from .services.drift import compare_frames
from .services.llm import get_diagnosis_provider

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log=logging.getLogger("anofind")
backup_path = migrate_legacy_auth_schema(engine, Base.metadata)
if backup_path:
    log.info("Migrated local database to single-user schema; backup saved at %s", backup_path)
Base.metadata.create_all(bind=engine)
DATA_DIR.mkdir(parents=True, exist_ok=True)
app=FastAPI(title=APP_NAME, version="1.0.0", description="Autonomous Data Quality & Anomaly Detection Platform")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

class RuleSet(BaseModel): rules: list[dict] = Field(default_factory=list,max_length=100)
class RuleCreate(BaseModel): name: str = Field(min_length=1,max_length=200); type: str; column: str = "*"; config: dict = {}
class DetectRequest(BaseModel): method: str = "iqr"; threshold: float = Field(default=3.0,gt=0); contamination: float = Field(default=.05,ge=.001,le=.5); neighbors: int = Field(default=20,ge=2,le=1000)
class DriftRequest(BaseModel): reference_id: int; current_id: int; threshold: float = Field(default=.1,ge=0,le=1)
class CleaningApply(BaseModel): actions: list[dict] = Field(default_factory=list)
class AIExplainRequest(BaseModel): analysis_id: int | None = None; dataset_name: str | None = None; quality_score: float | None = None; validation: list[dict] = Field(default_factory=list,max_length=100); anomalies: list[dict] = Field(default_factory=list,max_length=30); drift: dict | None = None; recommendations: list[dict] = Field(default_factory=list,max_length=100)

@app.get("/api/health")
def health(): return {"status":"ok","service":APP_NAME}

@app.get("/api/datasets")
def list_datasets(db:Session=Depends(get_db)):
    rows=db.scalars(select(Dataset).order_by(Dataset.created_at.desc())).all()
    return [{"id":d.id,"name":d.name,"filename":d.filename,"is_demo":d.is_demo,"row_count":d.row_count,"column_count":d.column_count,"columns":d.columns,"created_at":d.created_at,"latest_score":d.analyses[-1].quality_score if d.analyses else None} for d in rows]

def get_dataset(db, dataset_id):
    d=db.get(Dataset, dataset_id)
    if not d: raise HTTPException(404,"Dataset not found")
    return d

@app.post("/api/datasets/upload",status_code=201)
async def upload_dataset(file:UploadFile=File(...),name:str|None=Form(None),db:Session=Depends(get_db)):
    path,digest,filename=await save_upload(file)
    prior=db.scalar(select(Dataset).where(Dataset.content_hash==digest))
    if prior: return {"id":prior.id,"duplicate":True,"message":"This file is already in your library"}
    try: df=read_frame(path)
    except Exception as e: path.unlink(missing_ok=True); raise HTTPException(400,f"Could not parse dataset: {e}")
    if len(df.columns)==0: raise HTTPException(400,"Dataset has no columns")
    d=Dataset(name=(name or Path(filename).stem)[:240],filename=filename,file_path=str(path),content_hash=digest,row_count=len(df),column_count=len(df.columns),columns=[str(c) for c in df.columns]); db.add(d); db.flush(); db.add(DatasetVersion(dataset_id=d.id,version_number=1,file_path=str(path),content_hash=digest,row_count=len(df))); db.add(AuditLog(action="dataset.upload",resource_type="dataset",resource_id=str(d.id),details={"filename":filename,"rows":len(df)})); db.commit(); db.refresh(d)
    return {"id":d.id,"name":d.name,"filename":filename,"row_count":d.row_count,"column_count":d.column_count,"columns":d.columns,"duplicate":False}

@app.post("/api/datasets/demo/{kind}",status_code=201)
def add_demo(kind:str,db:Session=Depends(get_db)):
    import numpy as np
    rng=np.random.default_rng(7); n=300
    df=pd.DataFrame({"customer_id":range(1,n+1),"name":[f"Customer {i}" for i in range(1,n+1)],"email":[f"user{i}@example.com" for i in range(1,n+1)],"age":rng.integers(18,76,n),"region":rng.choice(["North","South","East","West"],n),"spend":rng.normal(240,70,n).round(2)})
    if kind=="missing": df.loc[rng.choice(n,35,replace=False),"email"]=None; df.loc[rng.choice(n,22,replace=False),"spend"]=None
    elif kind=="outliers": df.loc[[3,18,42,89,155],"spend"]=[1800,2400,3100,4000,5000]
    elif kind=="shifted": df["spend"]=rng.normal(420,100,n).round(2)
    elif kind=="duplicates": df=pd.concat([df,df.iloc[:15]],ignore_index=True)
    elif kind not in ("clean","retail"): raise HTTPException(404,"Choose clean, missing, duplicates, outliers, shifted, or retail")
    if kind=="retail": df=pd.DataFrame({"order_id":range(1001,1301),"category":rng.choice(["Books","Home","Electronics"],n),"quantity":rng.integers(-1,12,n),"unit_price":rng.normal(45,25,n).round(2),"customer_email":[f"buyer{i}@example.com" for i in range(n)]}); df.loc[[4,11,90],"unit_price"]=-1
    folder=DATA_DIR/"datasets"; folder.mkdir(parents=True,exist_ok=True); path=folder/f"demo-{kind}-{int(time.time()*1000)}.csv"; df.to_csv(path,index=False)
    import hashlib
    digest=hashlib.sha256(path.read_bytes()).hexdigest(); d=Dataset(name=f"Demo: {kind.title()}",filename=path.name,file_path=str(path),content_hash=digest,is_demo=True,row_count=len(df),column_count=len(df.columns),columns=list(df.columns)); db.add(d); db.flush(); db.add(DatasetVersion(dataset_id=d.id,version_number=1,file_path=str(path),content_hash=digest,row_count=len(df))); db.add(AuditLog(action="dataset.demo_created",resource_type="dataset",resource_id=str(d.id),details={"kind":kind})); db.commit(); db.refresh(d)
    return {"id":d.id,"name":d.name,"is_demo":True,"row_count":d.row_count,"column_count":d.column_count,"columns":d.columns}

@app.get("/api/datasets/{dataset_id}")
def dataset_detail(dataset_id:int,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id)
    return {"id":d.id,"name":d.name,"filename":d.filename,"is_demo":d.is_demo,"row_count":d.row_count,"column_count":d.column_count,"columns":d.columns,"created_at":d.created_at}

@app.get("/api/datasets/{dataset_id}/preview")
def dataset_preview(dataset_id:int,limit:int=50,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); df=read_frame(d.file_path).head(min(max(limit,1),200))
    return {"columns":[str(c) for c in df.columns],"rows":json.loads(df.to_json(orient="records",date_format="iso"))}

@app.post("/api/datasets/{dataset_id}/analyze")
def analyze(dataset_id:int,db:Session=Depends(get_db)):
    started=time.perf_counter(); d=get_dataset(db,dataset_id); df=read_frame(d.file_path)
    profile=profile_dataframe(df); validation,score=validate(df)
    anomalies=statistical_anomalies(df,"iqr")[:1000]
    recommendations=[]
    for c in profile["columns"]:
        if c["null_count"]: recommendations.append({"column":c["name"],"issue":"missing_values","count":c["null_count"],"suggestion":"Review null patterns; choose imputation or removal based on business meaning.","preview":"No source changes made."})
    if profile["duplicate_rows"]: recommendations.append({"column":"*","issue":"duplicates","count":profile["duplicate_rows"],"suggestion":"Review duplicate keys and decide a deterministic survivor policy.","preview":"No source changes made."})
    run=AnalysisRun(dataset_id=d.id,quality_score=score,profile=profile,validation=validation,anomalies=anomalies,recommendations=recommendations,duration_ms=int((time.perf_counter()-started)*1000)); db.add(run); db.flush(); db.add(AuditLog(action="analysis.run",resource_type="analysis",resource_id=str(run.id),details={"dataset_id":d.id,"quality_score":score}))
    critical=sum(1 for a in anomalies if a["severity"]=="critical")
    if score<QUALITY_ALERT_THRESHOLD or critical: db.add(Alert(dataset_id=d.id,analysis_id=run.id,severity="critical" if score<CRITICAL_QUALITY_THRESHOLD or critical else "warning",message=f"Analysis found quality score {score}% and {len(anomalies)} statistical outlier observations."))
    db.commit(); db.refresh(run)
    return {"id":run.id,"status":run.status,"quality_score":run.quality_score,"profile":run.profile,"validation":run.validation,"anomalies":run.anomalies,"recommendations":run.recommendations,"duration_ms":run.duration_ms,"created_at":run.created_at}

@app.get("/api/datasets/{dataset_id}/profile")
def profile(dataset_id:int,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); return profile_dataframe(read_frame(d.file_path))

@app.post("/api/datasets/{dataset_id}/validate")
def run_validation(dataset_id:int,payload:RuleSet,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); df=read_frame(d.file_path); saved_rules=db.scalars(select(ValidationRule).where(ValidationRule.dataset_id==d.id)).all(); rules=payload.rules if payload.rules else ([r.config for r in saved_rules if r.enabled] if saved_rules else None); results,score=validate(df,rules)
    run=AnalysisRun(dataset_id=d.id,quality_score=score,profile={},validation=results,anomalies=[],recommendations=[]); db.add(run); db.flush(); db.add_all([ValidationResult(analysis_id=run.id,result=item) for item in results]); db.add(AuditLog(action="validation.run",resource_type="analysis",resource_id=str(run.id),details={"dataset_id":d.id,"quality_score":score})); db.commit(); db.refresh(run)
    return {"analysis_id":run.id,"quality_score":score,"results":results,"score_definition":"Weighted average of per-rule passing record rates; inapplicable rules are excluded."}

@app.post("/api/datasets/{dataset_id}/anomalies")
def detect(dataset_id:int,payload:DetectRequest,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); df=read_frame(d.file_path)
    if payload.method in ("iqr","zscore","modified_zscore"): result=statistical_anomalies(df,payload.method,payload.threshold)
    elif payload.method in ("isolation_forest","lof"): result=ml_anomalies(df,payload.method,payload.contamination,payload.neighbors)
    else: raise HTTPException(400,"Unknown detector")
    run=AnalysisRun(dataset_id=d.id,quality_score=100,profile={},validation=[],anomalies=result[:1000],recommendations=[]); db.add(run); db.flush()
    findings=[]
    for finding in result[:1000]:
        row=AnomalyFinding(analysis_id=run.id,finding=finding); db.add(row); findings.append(row)
    db.add(AuditLog(action="anomaly.detect",resource_type="analysis",resource_id=str(run.id),details={"method":payload.method,"count":len(result)})); db.commit()
    return {"analysis_id":run.id,"method":payload.method,"count":len(result),"findings":[{"id":row.id,**row.finding} for row in findings[:1000]],"note":"A detector flags unusual observations; it does not establish that a record is erroneous."}

@app.post("/api/drift/compare")
def drift(payload:DriftRequest,db:Session=Depends(get_db)):
    ref=get_dataset(db,payload.reference_id); cur=get_dataset(db,payload.current_id)
    if ref.id==cur.id: raise HTTPException(400,"Choose two different datasets")
    result=compare_frames(read_frame(ref.file_path),read_frame(cur.file_path),payload.threshold)
    db.add(DriftAnalysis(reference_dataset_id=ref.id,current_dataset_id=cur.id,result=result)); db.add(AuditLog(action="drift.compare",resource_type="dataset_pair",resource_id=f"{ref.id}:{cur.id}",details={"threshold":payload.threshold})); db.commit()
    return {"reference":{"id":ref.id,"name":ref.name},"current":{"id":cur.id,"name":cur.name},**result}

@app.get("/api/analysis")
def history(limit:int=50,db:Session=Depends(get_db)):
    rows=db.scalars(select(AnalysisRun).order_by(AnalysisRun.created_at.desc()).limit(min(max(limit,1),200))).all()
    return [{"id":r.id,"dataset_id":r.dataset_id,"dataset_name":r.dataset.name,"status":r.status,"quality_score":r.quality_score,"anomaly_count":len(r.anomalies),"duration_ms":r.duration_ms,"created_at":r.created_at} for r in rows]

@app.get("/api/analysis/{run_id}")
def get_analysis(run_id:int,db:Session=Depends(get_db)):
    r=db.scalar(select(AnalysisRun).where(AnalysisRun.id==run_id))
    if not r: raise HTTPException(404,"Analysis not found")
    return {"id":r.id,"dataset_id":r.dataset_id,"status":r.status,"quality_score":r.quality_score,"profile":r.profile,"validation":r.validation,"anomalies":r.anomalies,"recommendations":r.recommendations,"created_at":r.created_at}

@app.get("/api/dashboard")
def dashboard(days:int|None=Query(None,ge=1,le=365),dataset_id:int|None=None,db:Session=Depends(get_db)):
    since=datetime.now(timezone.utc)-timedelta(days=days) if days else None
    dataset_query=select(Dataset)
    run_query=select(AnalysisRun)
    alert_query=select(Alert).where(Alert.resolved==False)
    drift_query=select(DriftAnalysis)
    if dataset_id is not None:
        dataset_query=dataset_query.where(Dataset.id==dataset_id); run_query=run_query.where(AnalysisRun.dataset_id==dataset_id); alert_query=alert_query.where(Alert.dataset_id==dataset_id); drift_query=drift_query.where((DriftAnalysis.reference_dataset_id==dataset_id)|(DriftAnalysis.current_dataset_id==dataset_id))
    if since is not None:
        run_query=run_query.where(AnalysisRun.created_at>=since); alert_query=alert_query.where(Alert.created_at>=since); drift_query=drift_query.where(DriftAnalysis.created_at>=since)
    datasets=db.scalars(dataset_query).all(); runs=db.scalars(run_query.order_by(AnalysisRun.created_at.desc()).limit(100)).all(); alerts=db.scalars(alert_query).all(); drift_runs=db.scalars(drift_query).all()
    latest={}
    for r in runs: latest.setdefault(r.dataset_id,r)
    return {"dataset_count":len(datasets),"records_processed":sum(r.profile.get("row_count",r.dataset.row_count) for r in runs),"average_quality_score":round(sum(x.quality_score for x in latest.values())/max(len(latest),1),2) if latest else None,"critical_issues":sum(a.severity=="critical" for a in alerts),"warning_issues":sum(a.severity=="warning" for a in alerts),"anomalies_detected":sum(len(r.anomalies) for r in latest.values()),"drift_alerts":sum(bool(r.result.get("drifted_columns")) for r in drift_runs),"recent_activity":[{"id":r.id,"dataset":r.dataset.name,"quality_score":r.quality_score,"anomaly_count":len(r.anomalies),"created_at":r.created_at} for r in runs[:10]],"analysis_trend":[{"id":r.id,"date":r.created_at.isoformat(),"dataset":r.dataset.name,"quality_score":r.quality_score,"anomaly_count":len(r.anomalies)} for r in reversed(runs[:30])],"datasets":[{"id":d.id,"name":d.name,"row_count":d.row_count,"is_demo":d.is_demo,"latest_score":latest[d.id].quality_score if d.id in latest else None} for d in datasets]}

@app.get("/api/alerts")
def alerts(db:Session=Depends(get_db)):
    rows=db.scalars(select(Alert).order_by(Alert.created_at.desc()).limit(200)).all()
    return [{"id":a.id,"dataset_id":a.dataset_id,"severity":a.severity,"message":a.message,"resolved":a.resolved,"created_at":a.created_at} for a in rows]

@app.post("/api/alerts/{alert_id}/resolve")
def resolve_alert(alert_id:int,db:Session=Depends(get_db)):
    a=db.scalar(select(Alert).where(Alert.id==alert_id))
    if not a: raise HTTPException(404,"Alert not found")
    a.resolved=True; db.commit(); return {"id":a.id,"resolved":True}

@app.post("/api/ai/explain")
def ai_explain(payload:AIExplainRequest,db:Session=Depends(get_db)):
    # Only structured findings are accepted; no dataset rows are sent to a provider.
    summary={"dataset_name":payload.dataset_name,"quality_score":payload.quality_score,"validation":payload.validation,"anomalies":payload.anomalies,"drift":payload.drift,"recommendations":payload.recommendations}
    analysis=None
    if payload.analysis_id is not None:
        analysis=db.scalar(select(AnalysisRun).where(AnalysisRun.id==payload.analysis_id))
        if not analysis: raise HTTPException(404,"Analysis not found")
    provider=get_diagnosis_provider(GEMINI_API_KEY)
    if provider is None:
        response={"available":False,"provider":"Gemini","message":"AI diagnosis is disabled. Configure GEMINI_API_KEY to enable explanations. Your analysis data stays local.","observed_facts":summary,"hypotheses":[]}
        if analysis: db.add(AIExplanation(analysis_id=analysis.id,provider="Gemini",response=response)); db.commit()
        return response
    try:
        response={"available":True,"provider":provider.name,"result":provider.explain(summary)}
        if analysis: db.add(AIExplanation(analysis_id=analysis.id,provider=provider.name,response=response)); db.commit()
        return response
    except Exception as e:
        log.exception("Gemini request failed"); response={"available":False,"provider":provider.name,"message":"Gemini explanation unavailable; try again later.","error_type":type(e).__name__}
        if analysis: db.add(AIExplanation(analysis_id=analysis.id,provider=provider.name,response=response)); db.commit()
        return response

@app.get("/api/reports/{run_id}.json")
def report_json(run_id:int,db:Session=Depends(get_db)):
    r=db.scalar(select(AnalysisRun).where(AnalysisRun.id==run_id))
    if not r: raise HTTPException(404,"Analysis not found")
    return {"dataset":{"id":r.dataset.id,"name":r.dataset.name,"is_demo":r.dataset.is_demo},"analysis":{"id":r.id,"created_at":r.created_at,"duration_ms":r.duration_ms,"quality_score":r.quality_score,"profile":r.profile,"validation":r.validation,"anomalies":r.anomalies,"recommendations":r.recommendations}}

@app.get("/api/reports/{run_id}.csv")
def report_csv(run_id:int,db:Session=Depends(get_db)):
    r=db.scalar(select(AnalysisRun).where(AnalysisRun.id==run_id))
    if not r: raise HTTPException(404,"Analysis not found")
    import io,csv
    out=io.StringIO(); w=csv.writer(out); w.writerow(["dataset","analysis_id","quality_score","finding_type","column","row_index","score","explanation"])
    for a in r.anomalies: w.writerow([r.dataset.name,r.id,r.quality_score,"anomaly",a.get("column",",".join(a.get("affected_columns",[]))),a.get("row_index"),a.get("score"),a.get("explanation")])
    return StreamingResponse(iter([out.getvalue()]),media_type="text/csv",headers={"Content-Disposition":f"attachment; filename=anofind-report-{r.id}.csv"})

@app.get("/api/reports/{run_id}.pdf")
def report_pdf(run_id:int,db:Session=Depends(get_db)):
    r=db.scalar(select(AnalysisRun).where(AnalysisRun.id==run_id))
    if not r: raise HTTPException(404,"Analysis not found")
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
        import io
        buff=io.BytesIO(); c=canvas.Canvas(buff,pagesize=letter); y=750
        lines=[f"ANOFIND Analysis Report — {r.dataset.name}",f"Analysis #{r.id} | {r.created_at}",f"Quality score: {r.quality_score}%",f"Rows: {r.profile.get('row_count','n/a')} | Columns: {r.profile.get('column_count','n/a')}",f"Detected anomalies: {len(r.anomalies)}",f"Validation rules: {len(r.validation)}", "", "Findings (first 25):"]
        lines += [f"Row {x.get('row_index')} — {x.get('method')} — {x.get('explanation','')[:90]}" for x in r.anomalies[:25]]
        for line in lines:
            c.drawString(45,y,str(line)[:115]); y-=18
            if y<45: c.showPage(); y=750
        c.save(); buff.seek(0); return StreamingResponse(buff,media_type="application/pdf",headers={"Content-Disposition":f"attachment; filename=anofind-report-{r.id}.pdf"})
    except ImportError: raise HTTPException(501,"PDF export requires reportlab; install backend requirements")

@app.get("/api/cleaning/{dataset_id}/preview")
def cleaning_preview(dataset_id:int,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); df=read_frame(d.file_path); actions=[]
    for c in df.columns:
        nulls=int(df[c].isna().sum())
        if nulls: actions.append({"column":str(c),"operation":"fill_missing_numeric_median" if pd.api.types.is_numeric_dtype(df[c]) else "leave_missing_for_review","affected_rows":nulls,"preview":f"Would fill {nulls} numeric nulls with median" if pd.api.types.is_numeric_dtype(df[c]) else f"Found {nulls} nulls; manual policy required"})
    duplicates=int(df.duplicated().sum())
    if duplicates: actions.append({"column":"*","operation":"remove_duplicate_rows","affected_rows":duplicates,"preview":f"Would drop {duplicates} exact duplicate rows"})
    return {"dataset_id":d.id,"source_unchanged":True,"actions":actions,"preview_rows":json.loads(df.head(20).to_json(orient="records"))}


@app.post("/api/cleaning/{dataset_id}/apply")
def apply_cleaning(dataset_id:int,payload:CleaningApply,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); df=read_frame(d.file_path); steps=[]
    for action in payload.actions:
        operation=action.get("operation"); column=action.get("column")
        if operation=="fill_missing_numeric_median":
            if column not in df.columns or not pd.api.types.is_numeric_dtype(df[column]): raise HTTPException(400,"Median fill is only supported for numeric columns")
            count=int(df[column].isna().sum()); median=df[column].median()
            if pd.isna(median): raise HTTPException(400,"Cannot fill an all-empty numeric column")
            df[column]=df[column].fillna(median); steps.append({"operation":operation,"column":column,"rows_changed":count,"fill_value":float(median)})
        elif operation=="remove_duplicate_rows":
            count=int(df.duplicated().sum()); df=df.drop_duplicates().reset_index(drop=True); steps.append({"operation":operation,"rows_removed":count})
        else: raise HTTPException(400,"Unsupported cleaning operation")
    if not steps: raise HTTPException(400,"Select at least one supported recommendation")
    folder=DATA_DIR/"cleaned"; folder.mkdir(parents=True,exist_ok=True); output=folder/f"dataset-{d.id}-cleaned-{int(time.time()*1000)}.csv"; df.to_csv(output,index=False)
    history=TransformationHistory(dataset_id=d.id,source_path=d.file_path,output_path=str(output),steps=steps); db.add(history); db.flush(); db.add(AuditLog(action="dataset.cleaning_applied",resource_type="dataset",resource_id=str(d.id),details={"steps":steps,"history_id":history.id})); db.commit(); db.refresh(history)
    return {"history_id":history.id,"rows":len(df),"columns":len(df.columns),"steps":steps,"download_url":f"/api/cleaning/{d.id}/export/{history.id}","source_unchanged":True}

@app.get("/api/cleaning/{dataset_id}/history")
def cleaning_history(dataset_id:int,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); rows=db.scalars(select(TransformationHistory).where(TransformationHistory.dataset_id==d.id).order_by(TransformationHistory.created_at.desc())).all()
    return [{"id":r.id,"steps":r.steps,"created_at":r.created_at,"download_url":f"/api/cleaning/{d.id}/export/{r.id}"} for r in rows]

@app.get("/api/cleaning/{dataset_id}/export/{history_id}")
def export_cleaned(dataset_id:int,history_id:int,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); h=db.scalar(select(TransformationHistory).where(TransformationHistory.id==history_id,TransformationHistory.dataset_id==d.id))
    if not h or not Path(h.output_path).is_file(): raise HTTPException(404,"Cleaned export not found")
    return StreamingResponse(open(h.output_path,"rb"),media_type="text/csv",headers={"Content-Disposition":f"attachment; filename=dataset-{d.id}-cleaned.csv"})


@app.patch("/api/anomalies/{finding_id}/decision")
def decide_finding(finding_id:int,payload:dict,db:Session=Depends(get_db)):
    decision=payload.get("decision")
    if decision not in {"confirmed_issue","expected_variation","false_positive","under_investigation"}: raise HTTPException(400,"Unsupported investigation decision")
    finding=db.scalar(select(AnomalyFinding).join(AnalysisRun).where(AnomalyFinding.id==finding_id))
    if not finding: raise HTTPException(404,"Finding not found")
    finding.decision=decision; db.add(AuditLog(action="anomaly.decision",resource_type="finding",resource_id=str(finding.id),details={"decision":decision})); db.commit()
    return {"id":finding.id,"decision":finding.decision}

@app.get("/api/analysis/{run_id}/findings")
def analysis_findings(run_id:int,db:Session=Depends(get_db)):
    run=db.scalar(select(AnalysisRun).where(AnalysisRun.id==run_id))
    if not run: raise HTTPException(404,"Analysis not found")
    rows=db.scalars(select(AnomalyFinding).where(AnomalyFinding.analysis_id==run.id)).all()
    return [{"id":r.id,"decision":r.decision,**r.finding} for r in rows]


@app.get("/api/datasets/{dataset_id}/rules")
def list_rules(dataset_id:int,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); rows=db.scalars(select(ValidationRule).where(ValidationRule.dataset_id==d.id).order_by(ValidationRule.id)).all()
    return [{"id":r.id,"name":r.name,"type":r.rule_type,"config":r.config,"enabled":r.enabled} for r in rows]

@app.post("/api/datasets/{dataset_id}/rules",status_code=201)
def create_rule(dataset_id:int,payload:RuleCreate,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id)
    if payload.type not in SUPPORTED_RULES: raise HTTPException(400,"Unsupported validation rule type")
    config={**payload.config,"name":payload.name,"type":payload.type,"column":payload.column}
    if payload.column=="*" and payload.type not in {"not_null","no_duplicates","min","max","range"}: raise HTTPException(400,"Choose a dataset column for this rule")
    if payload.column!="*" and payload.column not in d.columns: raise HTTPException(400,"Column is not in this dataset")
    if payload.type=="consistency_equals" and config.get("other_column") not in d.columns: raise HTTPException(400,"Choose a valid comparison column")
    row=ValidationRule(dataset_id=d.id,name=payload.name,rule_type=payload.type,config=config); db.add(row); db.add(AuditLog(action="validation_rule.create",resource_type="dataset",resource_id=str(d.id),details={"name":payload.name})); db.commit(); db.refresh(row)
    return {"id":row.id,"name":row.name,"type":row.rule_type,"config":row.config,"enabled":row.enabled}

@app.patch("/api/datasets/{dataset_id}/rules/{rule_id}")
def update_rule(dataset_id:int,rule_id:int,payload:dict,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); row=db.scalar(select(ValidationRule).where(ValidationRule.id==rule_id,ValidationRule.dataset_id==d.id))
    if not row: raise HTTPException(404,"Validation rule not found")
    if "enabled" in payload: row.enabled=bool(payload["enabled"])
    if "name" in payload: row.name=str(payload["name"])[:200]; row.config={**row.config,"name":row.name}
    if "config" in payload:
        config=payload["config"]
        if config.get("type") not in SUPPORTED_RULES: raise HTTPException(400,"Unsupported validation rule type")
        if config.get("column","*")=="*" and config.get("type") not in {"not_null","no_duplicates","min","max","range"}: raise HTTPException(400,"Choose a dataset column for this rule")
        if config.get("column","*")!="*" and config.get("column") not in d.columns: raise HTTPException(400,"Column is not in this dataset")
        if config.get("type")=="consistency_equals" and config.get("other_column") not in d.columns: raise HTTPException(400,"Choose a valid comparison column")
        row.config=config; row.rule_type=config["type"]; row.name=str(config.get("name",row.name))[:200]
    db.add(AuditLog(action="validation_rule.update",resource_type="rule",resource_id=str(row.id),details={"enabled":row.enabled})); db.commit(); return {"id":row.id,"name":row.name,"type":row.rule_type,"config":row.config,"enabled":row.enabled}

@app.delete("/api/datasets/{dataset_id}/rules/{rule_id}",status_code=204)
def delete_rule(dataset_id:int,rule_id:int,db:Session=Depends(get_db)):
    d=get_dataset(db,dataset_id); row=db.scalar(select(ValidationRule).where(ValidationRule.id==rule_id,ValidationRule.dataset_id==d.id))
    if not row: raise HTTPException(404,"Validation rule not found")
    db.add(AuditLog(action="validation_rule.delete",resource_type="rule",resource_id=str(row.id),details={})); db.delete(row); db.commit()
