# ANOFIND architecture

ANOFIND is a local, single-user data-quality workbench. It has no accounts, login, API tokens or authorization middleware. Keep the API on loopback; this architecture is for trusted local use.

## System overview

```mermaid
flowchart LR
    Browser[Next.js App Router<br/>TypeScript UI · localhost:3000] -->|JSON + multipart| API[FastAPI routes<br/>localhost:8000]
    API --> Services[Analysis services<br/>Pandas · NumPy · SciPy · scikit-learn]
    API --> DB[(SQLite<br/>metadata + results)]
    API --> Files[(Local files<br/>original + cleaned CSVs)]
    Services --> DB
    Services --> Files
    API --> AI[Diagnosis provider]
    AI -->|GEMINI_API_KEY set<br/>structured summary only| Gemini[Gemini 2.0 Flash]
    AI -->|no key| Fallback[Local observed-facts fallback]
```

The frontend renders pages under `frontend/app` and calls `frontend/lib/api.ts`. The API routes live in `backend/app/main.py`; service functions are isolated under `backend/app/services`. SQLite stores dataset metadata and analysis outputs. Source files and cleaned CSV exports remain in local directories.

## Workflow diagrams

- [System architecture](assets/architecture/system-architecture.mmd)
- [Ingestion and profiling](assets/architecture/ingestion-profiling.mmd)
- [Anomaly detection](assets/architecture/anomaly-detection.mmd)
- [Drift detection](assets/architecture/drift-detection.mmd)
- [AI diagnosis](assets/architecture/ai-diagnosis.mmd)
- [Database entity relationships](assets/architecture/database-erd.mmd)

## Data lifecycle

1. The browser submits an upload or requests a generated sample.
2. `services/dataio.py` enforces allowed extensions and the byte limit, calculates a SHA-256 digest, and stores a content-addressed source file. Pandas parses it; `Dataset` and `DatasetVersion` rows record its metadata.
3. Profiling, built-in validation and IQR findings operate on the DataFrame. `AnalysisRun` stores the result; low scores or critical findings may create an `Alert`.
4. Specialized anomaly and drift endpoints persist their runs. Cleaning can write a new file and a `TransformationHistory` record; it does not overwrite the uploaded source.
5. Dashboard, history, alerts and report endpoints read the saved results. JSON and CSV reports are built from run data; PDF export uses ReportLab.

## Persistence model

The schema is defined by SQLAlchemy models in `backend/app/db/models.py`. A dataset has versions, analysis runs, saved validation rules, alerts and cleaning history. Analysis runs can have normalized validation results, column profiles, anomaly findings, cleaning recommendations and AI explanations. Drift records connect two datasets. Audit records store application actions. See the [ER diagram](assets/architecture/database-erd.mmd).

## AI boundary

With no `GEMINI_API_KEY`, diagnosis returns a local structured summary and no generated hypotheses. If configured, the provider sends the selected structured summary to Gemini 2.0 Flash and validates that the response has observed facts, hypotheses and next steps. Source dataset rows are not sent by default. Enabling the provider is an external data transfer and should follow the operator's privacy requirements.

## Existing database migration

At startup, `db/migrate.py` detects the former account schema. It writes a timestamped SQLite backup, builds a fresh database from current SQLAlchemy metadata and copies shared application columns. The account table and owner columns are omitted. The original file is replaced only after the copy and foreign-key check succeed. File storage is not removed. New databases are initialized from `Base.metadata` in `main.py`.

## Runtime boundaries

Analysis is synchronous and reads a complete DataFrame into memory. Statistical anomaly detection uses numeric columns. Isolation Forest and LOF use scikit-learn; numeric drift uses SciPy's two-sample KS test and categorical drift uses Jensen–Shannon divergence. These choices suit local demonstrations and learning, not unbounded production workloads.

See [Code Guide](CODE_GUIDE.md) for module-level details and [API Reference](API_REFERENCE.md) for routes.
