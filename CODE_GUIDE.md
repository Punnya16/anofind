# ANOFIND Code Guide

This guide explains the implementation that is in this repository. ANOFIND is a local, single-user application with a Next.js UI, FastAPI API, SQLite metadata store, and local dataset files. It does not contain an account, token, or permission system. Keep it bound to localhost.

## A. Architecture and request flow

```mermaid
flowchart TB
  UI[Next.js pages and Shell] -->|fetch JSON or multipart| Routes[FastAPI routes in main.py]
  Routes --> DataIO[services/dataio.py]
  DataIO --> Files[(CSV / JSON / XLSX files)]
  Routes --> Profile[profiling.py]
  Routes --> Quality[quality.py]
  Routes --> Detection[detection.py]
  Routes --> Drift[drift.py]
  Routes --> DB[(SQLAlchemy models / SQLite)]
  Routes -. only selected summaries .-> LLM[Gemini provider when configured]
  Profile --> DF[Pandas DataFrame]
  Quality --> DF
  Detection --> DF
  Drift --> DF
```

The browser calls `frontend/lib/api.ts`, which builds `NEXT_PUBLIC_API_URL` (default `http://localhost:8000/api`), sends JSON or `FormData`, and turns non-2xx responses into JavaScript errors. It adds no bearer header. FastAPI route functions use `Depends(get_db)` for a request-scoped SQLAlchemy session. A route loads a file through `read_frame`, invokes a service, and optionally persists a result. Dataset values are not stored as SQL rows: SQLite keeps metadata and summaries, while files remain in the local storage directory.

The normal analysis path is: upload or sample → profile and validation → IQR findings and recommendations → save `AnalysisRun` → dashboard/history/report queries. Specialized operations (ML anomaly detection, drift, AI, cleaning) have their own routes and persistence.

## B. Important folders and files

```text
backend/
  app/main.py                 FastAPI startup, request models, routes and persistence
  app/core/config.py          Environment-backed local settings
  app/db/database.py          SQLAlchemy engine, session dependency and Base
  app/db/models.py            SQLite tables and relationships
  app/db/migrate.py           Backup-first legacy account-schema migration
  app/services/dataio.py      File checks, content hash, parsing and storage
  app/services/profiling.py   Per-column summaries
  app/services/quality.py     Rule evaluation and weighted score
  app/services/detection.py   Statistical and ML anomaly functions
  app/services/drift.py       Numeric and categorical distribution comparison
  app/services/llm.py         Optional Gemini provider boundary
  migrations/                 Alembic configuration and initial schema revision
  tests/                      Engine, API and migration checks
frontend/
  app/                        Next.js App Router pages and global styling
  components/Shell.tsx        Shared navigation and page frame
  lib/api.ts                  Browser-to-FastAPI request helper
  package.json                Scripts and client dependencies
data/samples/                 Three small, synthetic, representative CSVs
```

Other project-level files: `docker-compose.yml` is optional; `.env.example` shows environment variables; `SETUP_AND_DEPLOYMENT.md` describes local startup; `API_REFERENCE.md` describes every live route. `CODE_WALKTHROUGH.md`, `LEARNING_GUIDE.md`, and `INTERVIEW_PREPARATION.md` point to this guide or the new roadmap so they do not describe removed account behavior.

## C. Backend walkthrough

### Startup and database session

`app/main.py` imports the model metadata, calls `migrate_legacy_auth_schema(engine, Base.metadata)`, logs the backup path if an old schema was migrated, then runs `Base.metadata.create_all`. `FastAPI` is configured with CORS for the frontend origin. The app creates the configured data directory. `GET /api/health` is a small liveness response.

`db/database.py` reads `DATABASE_URL`, defaulting to `sqlite:///./anofind.db`. For SQLite it passes `check_same_thread=False` and enables foreign keys on each connection. `get_db()` yields one `SessionLocal` session and closes it in `finally`; route parameters such as `db: Session = Depends(get_db)` receive that session.

`db/migrate.py` runs only for a file-backed SQLite database with the old `users` table or `owner_id` columns. It creates a timestamped copy using SQLite's backup API, creates a temporary database from current model metadata, copies common columns in foreign-key order, checks `PRAGMA foreign_key_check`, and replaces the original only on success. The old auth-only columns are intentionally not copied. The backup remains next to the migrated DB. The migration does not delete any file under `storage/`.

### Request schemas and routes

Pydantic request classes in `main.py` are deliberately small:

- `RuleSet.rules`: zero to 100 rule dictionaries.
- `RuleCreate`: rule name, type, target column and config.
- `DetectRequest`: method, threshold, contamination and neighbor count with numeric bounds.
- `DriftRequest`: distinct reference/current dataset IDs and threshold.
- `CleaningApply.actions`: selected operations.
- `AIExplainRequest`: optional saved run plus bounded structured findings.

`get_dataset(db, dataset_id)` looks up a dataset by primary key and raises HTTP 404 if it does not exist. Every API route is available locally without credentials. FastAPI still validates path/query/body data, and routes return 4xx responses for missing IDs, unsupported formats, malformed inputs and invalid operations.

`main.py` groups the route workflows:

1. **Datasets:** list, upload, synthetic sample, details, preview, profile and one-click analysis.
2. **Quality and anomalies:** run configured/built-in rules; execute IQR/Z/modified-Z or ML methods; save findings and investigation decisions.
3. **Monitoring:** compare two datasets, summarize dashboard metrics, list and resolve alerts.
4. **AI and reports:** explain a bounded summary, then export a saved run as JSON, CSV or PDF.
5. **Cleaning:** preview, apply explicitly selected supported changes, list exports and stream a separate cleaned CSV.
6. **Rules:** create, update/enable, list and delete per-dataset validation rules.

When `analyze` runs, it times work, reads the DataFrame, calls `profile_dataframe`, `validate`, and `statistical_anomalies(..., "iqr")`, creates missing/duplicate recommendations, writes an `AnalysisRun`, and creates an `Alert` when configured thresholds or critical anomalies are crossed. The source file is not rewritten.

### Ingestion and profiling

`services/dataio.py:save_upload(upload)` accepts `.csv`, `.json` and `.xlsx`, reads no more than `UPLOAD_LIMIT_MB + 1` bytes, rejects empty/oversized files, computes SHA-256 and stores bytes as `DATA_DIR/datasets/<digest><extension>`. The client filename is metadata, never the storage path. Same-content uploads are checked against the dataset hash. `read_frame(path)` chooses `pandas.read_csv`, `read_json` (records, then JSON Lines fallback), or `read_excel`.

`services/profiling.py:profile_dataframe(df)` returns JSON-safe counts and per-column metrics. Numeric inference requires at least 90% of non-null entries to parse numerically. Numeric summaries include mean, median, sample standard deviation, min/max and quantiles at 5%, 25%, 50%, 75%, and 95%. Non-numeric columns include their top 12 frequencies. The whole DataFrame is loaded in memory; the upload cap defaults to 25 MB.

### Validation and score

`services/quality.py:validate(df, rules=None)` evaluates rules row by row. Default checks are not-null (.40), duplicate rows (.25), email (.20), and nonnegative numeric values (.15). Supported custom types are `not_null`, `no_duplicates`, `unique`, `min`, `max`, `range`, `string_length`, `regex`, `email`, `valid_date`, `freshness`, `allowed_values`, `referential_integrity`, and `consistency_equals`.

Each result contains `applicable`, `failed_count`, `total_count`, up to 100 failed row indexes and a nonnegative weight. Applicable rules contribute:

```text
score = 100 × Σ(weight × (1 − failed_count / total_count)) / Σ(weight)
```

An inapplicable rule is excluded from numerator and denominator. Empty active weight falls back to a denominator of one. The score reflects these configured rules, not business truth.

### Anomaly algorithms

`statistical_anomalies(df, method, threshold)` selects numeric columns, evaluates each independently and emits row index, column/value, score, severity and explanation. `method="zscore"` uses:

```text
z = (x − mean) / population_std
```

Rows with `abs(z) > threshold` are flagged. A zero standard deviation is replaced by one. `modified_zscore` uses `0.6745 × (x − median) / MAD`, which is less sensitive to extreme values in the reference sample. `iqr` uses Q1/Q3, IQR = Q3−Q1 and Tukey limits Q1−1.5×IQR / Q3+1.5×IQR; its threshold argument is not used by that branch.

`ml_anomalies(df, method, contamination, neighbors)` imports scikit-learn only when called. It selects numeric columns, median-imputes, applies `RobustScaler`, clamps contamination to 0.001–0.5, then uses either `IsolationForest(n_estimators=150, random_state=42)` or `LocalOutlierFactor`. LOF neighbors are capped at row-count minus one. Returned ML findings include ranked scores and the three largest standardized column deviations as explanatory clues, not formal feature attribution.

There is **no ensemble/voting detector** in the source. Running several detectors and comparing their separate outputs is manual. A flagged point is a prompt to investigate, not proof of a bad record.

### Drift

`services/drift.py:compare_frames(reference, current, threshold)` reports added/removed column names and compares same-name columns. Numeric-like columns use SciPy's two-sample Kolmogorov–Smirnov statistic D and p-value. The column is drifted when `D >= threshold` and `p < .05`. Other columns use Jensen–Shannon divergence over normalized category frequencies:

```text
JSD(P,Q) = ½ KL(P || M) + ½ KL(Q || M), where M = (P+Q)/2
```

The category is drifted when JSD ≥ threshold. A missingness-rate shift ≥ threshold×100 percentage points also flags the column. The result separates test statistic, p-value and effect size. Statistical evidence is not a business-impact assessment.

### AI, cleaning and reports

`services/llm.py` defines a provider protocol and `GeminiDiagnosisProvider`. The API passes the selected run summary—not the DataFrame—to the provider. Without `GEMINI_API_KEY`, `/api/ai/explain` returns an explicit disabled response and keeps working locally. Gemini responses are requested as JSON and checked for `observed_facts`, `hypotheses`, and `next_steps`.

Cleaning preview returns proposed numeric-median fills and exact duplicate removal. `/apply` accepts only those two operation types, validates numeric columns and nonempty medians, and writes a new timestamped CSV below `storage/cleaned/`. It stores transformation steps and leaves the original untouched. Categorical missing values are presented for human policy, not automatically changed.

JSON reports return saved profile, validation and findings. CSV flattens anomaly findings. PDF uses ReportLab and returns 501 if unavailable. `AnalysisRun`, `ValidationResult`, `AnomalyFinding`, `DriftAnalysis`, `AIExplanation`, `Alert`, `AuditLog` and `TransformationHistory` retain results and decisions.

## D. Database tables and key relationships

```mermaid
erDiagram
  DATASET ||--o{ ANALYSIS_RUN : owns
  DATASET ||--o{ DATASET_VERSION : has
  DATASET ||--o{ VALIDATION_RULE : configures
  DATASET ||--o{ ALERT : raises
  DATASET ||--o{ DRIFT_ANALYSIS : compared_in
  DATASET ||--o{ TRANSFORMATION_HISTORY : exports
  ANALYSIS_RUN ||--o{ VALIDATION_RESULT : has
  ANALYSIS_RUN ||--o{ ANOMALY_FINDING : has
  ANALYSIS_RUN ||--o{ CLEANING_RECOMMENDATION : has
  ANALYSIS_RUN ||--o{ AI_EXPLANATION : has
  ANALYSIS_RUN ||--o{ ALERT : raises
```

`Dataset` owns analysis runs and stores hash/path/columns/counts. `AnalysisRun` stores JSON summaries and status/score/timing. `DatasetVersion` currently records the initial uploaded/generated file version; there is no UI workflow for replacing and versioning a dataset. `ValidationRule` is editable and dataset-scoped. Findings have a decision state. Drift rows link reference/current dataset IDs. `AuditLog` stores event action and JSON details without an account identity. Database foreign keys are enabled for SQLite.

## E. Frontend walkthrough

`frontend/app` uses Next.js App Router: `page.tsx` is the dashboard at `/`; sibling folders map to datasets, upload, profiling, quality, anomalies, drift, AI, cleaning, reports, alerts and settings. There are no `/login`, `/register`, or account-profile pages. `layout.tsx` sets the document shell and metadata; `globals.css` defines the dark UI.

`components/Shell.tsx` supplies shared navigation and page framing. Pages use React `useState` for selectors/forms and `useEffect` to fetch initial values; the UI does not depend on a global state library. Actions call the JSON/multipart helper and update local page state. Dataset detail, quality rules, anomaly decisions and cleaned-file downloads are examples of user action → API call → backend result → rerender.

The dashboard uses Recharts for score, anomaly and dataset comparisons. Tables render API results directly; loading/empty/error messages are local component states. Forms are regular React inputs and browser events. Authentication-only dependencies (React Hook Form, resolver and Zod) have been removed.

## F. API walkthrough

All current routes are unauthenticated and listed with examples in [API_REFERENCE.md](API_REFERENCE.md). Typical sequence:

```sh
curl -F 'file=@data/samples/customers_clean.csv' http://localhost:8000/api/datasets/upload
curl -X POST http://localhost:8000/api/datasets/1/analyze
curl http://localhost:8000/api/analysis
curl http://localhost:8000/api/reports/1.json
```

Upload returns a dataset ID. Run analysis using it. Use the returned IDs for profile, validation, detectors, drift, reports and cleaning. FastAPI OpenAPI at `/docs` is generated from the same route definitions.

The route-to-function map below is the complete current API surface; the linked reference gives a request/response example and common errors for every entry.

| Method | URL | Function and purpose |
|---|---|---|
| GET | `/api/health` | `health` — liveness |
| GET | `/api/datasets` | `list_datasets` — library |
| POST | `/api/datasets/upload` | `upload_dataset` — multipart ingestion |
| POST | `/api/datasets/demo/{kind}` | `add_demo` — synthetic sample |
| GET | `/api/datasets/{dataset_id}` | `dataset_detail` — metadata |
| GET | `/api/datasets/{dataset_id}/preview` | `dataset_preview` — first rows |
| GET | `/api/datasets/{dataset_id}/profile` | `profile` — computed profile |
| POST | `/api/datasets/{dataset_id}/analyze` | `analyze` — default profile/quality/IQR run |
| POST | `/api/datasets/{dataset_id}/validate` | `run_validation` — rule evaluation |
| POST | `/api/datasets/{dataset_id}/anomalies` | `detect` — one detector |
| POST | `/api/drift/compare` | `drift` — compare and persist two datasets |
| GET | `/api/analysis` | `history` — recent runs |
| GET | `/api/analysis/{run_id}` | `get_analysis` — saved run detail |
| GET | `/api/dashboard` | `dashboard` — aggregate metrics |
| GET | `/api/alerts` | `alerts` — latest alerts |
| POST | `/api/alerts/{alert_id}/resolve` | `resolve_alert` — resolve an alert |
| POST | `/api/ai/explain` | `ai_explain` — optional explanation |
| GET | `/api/reports/{run_id}.json` | `report_json` — JSON export |
| GET | `/api/reports/{run_id}.csv` | `report_csv` — findings CSV |
| GET | `/api/reports/{run_id}.pdf` | `report_pdf` — PDF export |
| GET | `/api/cleaning/{dataset_id}/preview` | `cleaning_preview` — suggested edits |
| POST | `/api/cleaning/{dataset_id}/apply` | `apply_cleaning` — new cleaned CSV |
| GET | `/api/cleaning/{dataset_id}/history` | `cleaning_history` — prior outputs |
| GET | `/api/cleaning/{dataset_id}/export/{history_id}` | `export_cleaned` — download cleaned CSV |
| PATCH | `/api/anomalies/{finding_id}/decision` | `decide_finding` — record investigation outcome |
| GET | `/api/analysis/{run_id}/findings` | `analysis_findings` — run findings and decisions |
| GET | `/api/datasets/{dataset_id}/rules` | `list_rules` — saved checks |
| POST | `/api/datasets/{dataset_id}/rules` | `create_rule` — add check |
| PATCH | `/api/datasets/{dataset_id}/rules/{rule_id}` | `update_rule` — edit/enable/disable |
| DELETE | `/api/datasets/{dataset_id}/rules/{rule_id}` | `delete_rule` — remove check |

Common errors are HTTP 400 for invalid actions, 404 for unknown record IDs, 413 for oversize upload, 415 for unsupported file type, 422 for Pydantic request validation, and 501 when a requested optional export dependency is missing. ML detector calls need scikit-learn. The API reference shows concrete examples and the exact response shape for each endpoint.

## G. Extension recipes

### Add a detector

Add a function in `services/detection.py` that accepts a DataFrame and returns a list of JSON-safe findings. Add its method to `DetectRequest` validation/dispatch in `main.py`, add it to `frontend/app/anomalies/page.tsx`, test ordinary, constant and small samples, then document its score semantics. Keep the input source immutable.

### Add a validation rule

Implement a branch in `quality.validate`, add the type to `SUPPORTED_RULES`, validate its config in the rules API, wire controls into `frontend/app/quality/page.tsx`, and test applicable/inapplicable columns, nulls and failed-row indexes.

### Add a dashboard metric or endpoint

For a metric, extend `dashboard()` response in `main.py`, the `Data` type and card/chart in `frontend/app/page.tsx`. For a new endpoint, add a Pydantic request class if needed, a route using `Depends(get_db)`, a service for business logic, and API tests. The route needs no account dependency.

### Add a dataset format

Add the suffix to `services/dataio.py:ALLOWED`, parse it in `read_frame`, and test malformed/empty/oversized input. Continue using generated storage paths rather than the client-supplied filename.

### Change scoring

Edit rule weights and applicability/scoring in `services/quality.py:DEFAULT_RULES` and `validate`. Preserve the interpretation that each applicable rule contributes its passing-record fraction; update tests, the Quality UI explanation, and this guide together.

### Change AI provider

Implement `DiagnosisProvider.explain(summary)` in `services/llm.py` and update `get_diagnosis_provider`. Keep keys server-side, send only bounded structured summaries and validate provider output before returning it.

### Add a report format

Add a route near the report endpoints in `main.py`, serialize the saved `AnalysisRun`, set the correct media type and `Content-Disposition`, add a UI button in the reports page, and add a round-trip/API test.

### Add schema fields

Update `db/models.py`, create an Alembic revision, and test it against a copy of a populated SQLite database. Do not delete the user's database. Current app startup creates missing tables and has a purpose-built one-time account-schema migration; future alterations should be explicit Alembic migrations.

## H. Operational limitations

Local mode is single-user, unauthenticated and synchronous. Bind only to localhost. There is no multi-tenant boundary, job queue, streaming CSV parser, automatic dataset-version replacement, ensemble detector, or cloud object-store adapter. CSV/JSON/XLSX are read into Pandas memory. `UPLOAD_LIMIT_MB` is configurable; reduce it if the Mac runs low on memory. Keep the timestamped pre-migration database backup until you have verified the migrated data.
