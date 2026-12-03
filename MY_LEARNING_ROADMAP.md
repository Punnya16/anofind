# ANOFIND Learning Roadmap

Follow the levels in order. For each exercise, use a small synthetic dataset and explain the result before changing source code. The file paths below point to this repository.

## Level 1 — Python and Pandas foundations

**Learn:** functions, types, exceptions, lists/dictionaries, DataFrames, dtypes, nulls, filtering, grouping and vectorized operations.

**Study:** `backend/app/services/dataio.py`, `profiling.py`, `backend/tests/test_engines.py`.

**Exercises:** Load each CSV in `data/samples`; compare `isna`, `nunique`, `duplicated`, mean and median; add a profile metric and test it.

**Outcome:** Explain how raw bytes become a DataFrame and how one column summary is calculated.

**Interview questions:** Why prefer vectorized Pandas operations? How do nulls affect `mean`, `nunique` and `duplicated`? What is the difference between a Series dtype and inferred semantic type?

## Level 2 — Data engineering and data quality

**Learn:** ingestion, schema inference, idempotency, content hashes, validation rules, missingness, duplicates, transformations, ETL and pipeline observability.

**Study:** `services/dataio.py`, `services/quality.py`, `app/main.py` upload/analysis/cleaning routes, `Dataset` and `DatasetVersion` models.

**Exercises:** Upload the same file twice and trace the SHA-256 check; add a validation rule; preview and apply duplicate removal; confirm original bytes remain unchanged.

**Outcome:** Draw the local ingest → profile/validate → persist results → export flow and identify where row data and metadata live.

**Interview questions:** Why store bulk rows outside SQL? How would you make an ingest idempotent? How should a quality score handle inapplicable rules?

## Level 3 — Statistical anomaly detection

**Learn:** mean/standard deviation, robust statistics, median absolute deviation, quantiles, IQR, thresholds and false positives.

**Study:** `services/detection.py:statistical_anomalies`, `ALGORITHMS_EXPLAINED.md`.

**Exercises:** Add a known outlier to a numeric column; compare Z-score, modified Z-score and IQR; vary threshold and explain why results differ.

**Outcome:** Explain each detector's formula, assumptions and limitations, including zero spread and skewed distributions.

**Interview questions:** When is median/MAD preferable to mean/std? What controls the IQR fences? Does a statistical outlier mean a data error?

## Level 4 — Machine learning algorithms

**Learn:** unsupervised learning, feature scaling, imputation, contamination, tree isolation and local density.

**Study:** `services/detection.py:ml_anomalies`, `requirements-ml.txt`, Anomaly Detection page.

**Exercises:** Run Isolation Forest and LOF on clean/outlier samples; change contamination; compare flagged rows and their method-specific scores.

**Outcome:** Describe the preparation pipeline and contrast global isolation with local neighborhood density. Recognize scores are not calibrated probabilities.

**Interview questions:** Why scale features for distance-based methods? What does contamination control? When can LOF find a local outlier that Isolation Forest misses?

## Level 5 — Data drift and model evaluation

**Learn:** two-sample tests, KS statistic/p-value, effect size, categorical distributions, Jensen–Shannon divergence, schema and missingness drift.

**Study:** `services/drift.py`, Drift Monitoring page, drift routes in `app/main.py`.

**Exercises:** Compare `customers_clean.csv` with the shifted synthetic sample; alter only one categorical column; note added/removed columns and missingness shifts.

**Outcome:** Separate statistical significance from practical impact and describe the baseline/current comparison.

**Interview questions:** What does the KS p-value tell you? Why report effect size separately? How could a large sample make a tiny shift significant?

## Level 6 — FastAPI and backend engineering

**Learn:** HTTP methods/status codes, Pydantic validation, dependency injection, request sessions, exceptions, CORS and API tests.

**Study:** `backend/app/main.py`, `db/database.py`, `tests/test_api.py`, `API_REFERENCE.md`.

**Exercises:** Add one validated request field and endpoint; return 404 for unknown IDs; write an API test for success and malformed input.

**Outcome:** Trace a request from FastAPI route through database/service to response, and explain why each route uses `Depends(get_db)`.

**Interview questions:** How does FastAPI dependency injection work? Where should validation live? How would you handle long-running analysis without blocking a request?

## Level 7 — Next.js and frontend integration

**Learn:** App Router file mapping, client components, React state/effects, forms, Fetch API, loading/error states and charts.

**Study:** `frontend/app`, `components/Shell.tsx`, `lib/api.ts`, `frontend/package.json`.

**Exercises:** Add a small dashboard card from an existing API response; display a clear empty and failure state; add an action that posts JSON.

**Outcome:** Explain how `/datasets` maps to a page and how a UI click updates backend state and then the rendered page.

**Interview questions:** When does a component need `'use client'`? What should be in state? How do you prevent duplicate or stale requests?

## Level 8 — Database engineering

**Learn:** relational modeling, primary/foreign keys, indexes, JSON columns, transactions, SQLite and schema migration/backups.

**Study:** `db/models.py`, `db/database.py`, `db/migrate.py`, `migrations/`, `test_migration.py`.

**Exercises:** Draw the ER diagram; inspect a local DB read-only; add a model field with an explicit migration; test migration on a copy and verify rows remain.

**Outcome:** Explain why metadata belongs in SQLite, how cascade behavior works, and how the single-user migration preserves shared columns.

**Interview questions:** Which lookup needs an index and why? What is a foreign key? How do you make a migration recoverable?

## Level 9 — Generative AI integration

**Learn:** provider abstraction, prompt boundaries, JSON output, API keys, timeouts, data minimization and human review.

**Study:** `services/llm.py`, `/api/ai/explain`, Settings and AI pages.

**Exercises:** Use the no-key fallback; inspect the exact summary passed to a fake provider; validate missing/malformed JSON fields; avoid sending source rows.

**Outcome:** Describe the optional integration, its data boundary and why generated hypotheses need review.

**Interview questions:** How do you keep secrets server-side? What structured output validation is needed? How do you reduce sensitive data sent to an LLM?

## Level 10 — Deployment and system design

**Learn:** local runtime, containerization as optional packaging, backups, storage durability, CORS, scaling, queues, object storage, observability and threat boundaries.

**Study:** `SETUP_AND_DEPLOYMENT.md`, `ARCHITECTURE.md`, `docker-compose.yml`, `backend/Dockerfile`.

**Exercises:** Run without Docker; make a verified SQLite backup; design a chunked CSV path and async job API on paper; explain why this unauthenticated app must remain local.

**Outcome:** Present ANOFIND as a functioning local prototype and outline a safe path to multi-user production (authentication, authorization, managed DB/object storage, background jobs, monitoring and deployment security).

**Interview questions:** What breaks first as dataset size grows? How would you make jobs retryable? Which changes are needed before exposing the API to a network?

## Suggested capstone

Take one synthetic sample from upload through profile, custom rule, each anomaly method, drift comparison, optional AI fallback, cleaning preview/export and report generation. Explain which values are persisted, what remains in a file, where errors are handled, and which limitations you would tackle next.
