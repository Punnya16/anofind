# ANOFIND User Guide

ANOFIND runs on your computer. It has no account or login step. Keep the API local to your machine; this local edition does not authenticate network users.

## A. Getting started

### Requirements

Python 3.12, Node.js 20.19+, 22.13+, or 24+, and internet access for the first dependency install. The app does not require Docker, PostgreSQL, Redis, a Gemini key or a cloud account. Isolation Forest and LOF require the optional scikit-learn package.

### Install and start

From the repository root, use Terminal 1 for the backend:

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-ml.txt
python -m uvicorn app.main:app --reload
```

Use Terminal 2 for the frontend:

```sh
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>. The dashboard appears immediately. SQLite tables are created when the backend starts. API reference: <http://localhost:8000/docs>. Stop either service with `Ctrl+C` in its terminal.

To start later, activate the backend environment (`source backend/.venv/bin/activate` from the repository root) and run `cd backend && python -m uvicorn app.main:app --reload`. In another terminal, run `cd frontend && npm run dev`.

### First-time macOS Python issue

If `python -m venv .venv` fails during `ensurepip` on macOS 26.0–26.2 with Homebrew Python, use a Conda environment instead:

```sh
conda create -n anofind python=3.12 pip
conda activate anofind
python -c 'import pyexpat; print("pyexpat OK")'
```

Continue with the `pip install` and Uvicorn commands only if the check prints `pyexpat OK`. The failure can be a Homebrew Python/Expat compatibility problem, not an ANOFIND error.

## B. Dashboard

- **Datasets:** number of uploaded and generated datasets in the local library.
- **Records processed:** row counts from saved analysis runs; a dataset analyzed repeatedly contributes each saved run.
- **Quality score:** average of the latest saved score for each dataset.
- **Open issues:** unresolved critical and warning alerts. Thresholds are controlled by `QUALITY_ALERT_THRESHOLD` and `CRITICAL_QUALITY_THRESHOLD`.
- **Quality trend:** quality scores over recent analysis runs.
- **Anomaly trend:** flagged-observation counts from recent analyses.
- **Dataset health:** latest quality score per dataset.
- **Analysis activity:** recent saved runs, score and finding count.

The dashboard also has dataset and date filters. The API response includes anomaly and drift-alert counts; the page visualizes anomaly trend and lists open alerts under **Alerts**.

## C. Uploading datasets

1. Select **Upload data** in the left navigation.
2. Choose a `.csv`, `.xlsx` or `.json` file. The default limit is 25 MB.
3. Select **Upload dataset**. A successful upload opens its detail page with dimensions and a preview.
4. You can also choose a synthetic sample. Available examples include clean, missing values, duplicates, outliers, shifted distributions and retail data.

The original file is stored locally. The library lists datasets and detail pages. ANOFIND has no delete-dataset screen; avoid removing files manually unless you understand their database references. Dataset history in this version means saved analysis runs and an initial `DatasetVersion` record; replacing a dataset with a new version is not yet a UI workflow.

Common upload problems: `.txt` and other extensions return “Upload CSV, JSON, or XLSX files”; empty files are rejected; oversize files return a 413 message; invalid CSV/JSON/Excel content returns a parse error. A JSON upload may be records-oriented JSON or JSON Lines.

## D. Data profiling

Open **Data profiling**, choose a dataset and click **Profile dataset**. The report shows:

- **Rows / columns:** parsed table dimensions.
- **Nulls and missing percentage:** absent values per column.
- **Unique / cardinality:** distinct non-null count and the fraction unique among rows.
- **Mean / median:** arithmetic average and middle value for numeric-like columns.
- **Standard deviation:** sample spread; very large values can indicate high variability.
- **Min/max and percentiles:** range plus 5th, 25th, 50th, 75th and 95th percentile values.
- **Completeness:** percentage of cells that are not missing.
- **Duplicates:** exact duplicate rows.

Example: if a table has 100 rows and 10 missing cells out of 500 total cells, completeness is 98%. A median is less affected by one unusually high value than a mean. Text columns show frequent values instead of numeric statistics.

## E. Data quality

Choose **Data quality**, select a dataset and run the checks. The initial checks are completeness/not-null, duplicate rows, email format and nonnegative numeric values. Use the form to create a rule. Existing rules can be edited, enabled/disabled with the checkbox, or deleted. **Run validation** evaluates enabled rules; with no saved rules it uses the defaults. A custom rule may target a column or supported row-level numeric check.

Supported checks include not-null, duplicates, unique, minimum, maximum, range, string length, regex, email, date, freshness, allowed values, referential integrity and cross-column equality. The score is a weighted average of passing record rates among applicable rules. “Not applicable” means the selected rule could not be evaluated against the chosen column/configuration; it does not count as a pass.

Validation failures are shown by rule with failed and total record counts. The rule API stores failed row indexes for each result, though the current page emphasizes aggregate counts.

## F. Anomaly detection

Open **Anomaly detection**, select a dataset and method, then choose **Run detector**:

- **Z-score:** flags values several standard deviations from a column mean.
- **Modified Z-score:** uses median and median absolute deviation, reducing sensitivity to extremes.
- **IQR:** flags values below Q1−1.5×IQR or above Q3+1.5×IQR.
- **Isolation Forest:** isolates unusual rows through random feature splits.
- **Local Outlier Factor:** compares local point density with neighboring rows.

The statistical methods run per numeric column. The ML methods use numeric columns, median imputation and robust scaling. Install `requirements-ml.txt` if the UI reports that a scikit-learn module is missing. Finding scores have method-specific scales; do not compare an IQR score numerically with an Isolation Forest score as if they were calibrated probabilities.

Review the row, affected column(s), explanation and source context. Use the **Investigation** selector to mark a finding as confirmed issue, expected variation, false positive or under investigation. An anomaly is a statistical signal, not proof of an error. Legitimate rare cases can be unusual.

## G. Data drift

Open **Drift monitoring**. Choose a **Reference** dataset (the baseline distribution) and a **Current** dataset (the data to compare), then choose **Compare**. Use datasets with comparable columns and periods.

The result shows added/removed columns and, for each shared column, the test type, statistic, p-value where available, effect size, missingness shift and status. Numeric columns use the two-sample KS test; categorical columns use Jensen–Shannon divergence. Investigate schema changes, source-system releases, population changes, date windows and missingness changes before deciding whether drift is harmful.

## H. AI diagnosis

The app works without Gemini. Without a key, the AI page returns a local response explaining that external diagnosis is disabled. To enable Gemini, export the key in the terminal that starts the backend:

```sh
export GEMINI_API_KEY="your-key"
```

Restart the backend, open **AI diagnosis**, select a saved analysis and click **Explain findings**. ANOFIND sends structured profile/validation/anomaly/recommendation summaries, not full dataset rows by default. Provider responses are generated suggestions; review them against the source data and business rules before acting.

## I. Data cleaning

1. Choose **Cleaning** and a dataset.
2. Select **Preview suggestions**. Review missing numeric values and exact duplicate rows.
3. Select only the supported changes you want, then choose **Approve selected transformations**.
4. Download the generated CSV or retrieve it later from transformation history.

Supported apply operations are numeric median fill and exact duplicate removal. Categorical nulls require a human policy and are not automatically filled. Cleaning creates a separate CSV; the original upload stays unchanged. Check the preview and download before using the cleaned file elsewhere.

## J. Reports and history

**Reports** lists saved analysis runs. Each row can export JSON (profile, rules, findings and recommendations), CSV (flattened anomaly findings), or PDF (summary and first 25 findings). **Alerts** shows score/outlier alerts and allows resolving them. **History** and the dashboard show saved run chronology; a run is a snapshot, and later runs do not overwrite it.

## K. Troubleshooting

- **Backend won’t start:** activate the correct Python environment; install `backend/requirements.txt`; check that port 8000 is free. If Homebrew Python fails during `ensurepip` on macOS 26.0–26.2, use the Conda steps in Getting started.
- **Frontend won’t start:** verify Node is 20.19+, 22.13+, or 24+; run `npm install` from `frontend/`; check whether port 3000 is already in use.
- **API connection error:** keep the backend running at `http://localhost:8000`; visit `/api/health`; check `NEXT_PUBLIC_API_URL` if you changed the API address.
- **Invalid or unsupported upload:** use CSV, XLSX or JSON; make sure the file is nonempty and below `UPLOAD_LIMIT_MB`; validate the file syntax in its source application.
- **Analysis failure / memory pressure:** reduce file size or columns; Pandas loads the complete file into memory. Lower `UPLOAD_LIMIT_MB` if needed.
- **Gemini key missing:** this is optional. The rest of ANOFIND works; set `GEMINI_API_KEY` and restart the backend to enable external explanations.
- **Database error:** stop the backend before manually moving a DB. On startup, the legacy account migration creates a timestamped backup before replacing the schema. Keep that backup until the migrated library is confirmed.
- **Insufficient disk space:** inspect `backend/storage`, SQLite DB and timestamped backup sizes. The cleanup command only prunes old generated cleaned exports and runs dry by default: `cd backend && python -m app.retention --days 30`. It never removes uploaded originals or the DB.

For source-level extension and API details see the [Code Guide](CODE_GUIDE.md).
