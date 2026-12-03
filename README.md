<div align="center">

# ANOFIND

### Autonomous Data Quality & Anomaly Detection Platform

**Find anomalies. Understand data. Trust every pipeline.**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/UI-Next.js_16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-3da639.svg)](LICENSE)

ANOFIND is a local-first workbench for exploring data quality, unusual observations and distribution changes. Bring a CSV, JSON or Excel file, or start with synthetic examples. Profile it, run checks and detectors, review the results, and export reports—all from a browser dashboard.

[Quick start](#installation) · [Screenshots](#application-preview) · [Documentation](#documentation) · [Demo video](assets/demo/ANOFIND_PRODUCT_DEMO.mp4)

<br />

![ANOFIND product demo](assets/demo/anofind-demo.gif)

</div>

## Overview

Data problems often appear after records have passed through several systems. Missing values, duplicates, invalid formats, extreme observations and distribution shifts can make dashboards and downstream decisions less reliable. ANOFIND makes common data checks and exploratory analysis visible in one small local application.

The project is intended for data practitioners, students and engineering teams who want to inspect a dataset, understand what a detector flags, and keep a reproducible local history. A flagged observation is a lead for investigation; it is not proof that a record is wrong.

## Application preview

Screenshots below are from the running application using generated synthetic samples. They contain no uploaded personal datasets.

### Dashboard

![Dashboard with real synthetic demo analyses](assets/screenshots/dashboard.png)

### Ingestion and profiling

<p align="center">
  <img src="assets/screenshots/dataset-upload.png" alt="Upload and synthetic sample page" width="49%" />
  <img src="assets/screenshots/dataset-profiling.png" alt="Dataset profiling results" width="49%" />
</p>

### Quality and anomaly investigation

<p align="center">
  <img src="assets/screenshots/data-quality.png" alt="Data quality rules and score" width="49%" />
  <img src="assets/screenshots/anomaly-detection.png" alt="IQR anomaly results" width="49%" />
</p>

<p align="center">
  <img src="assets/screenshots/isolation-forest.png" alt="Isolation Forest results" width="49%" />
  <img src="assets/screenshots/local-outlier-factor.png" alt="Local Outlier Factor results" width="49%" />
</p>

### Drift, diagnosis and cleaning

<p align="center">
  <img src="assets/screenshots/drift-monitoring.png" alt="Reference and current distribution comparison" width="49%" />
  <img src="assets/screenshots/ai-diagnosis.png" alt="AI diagnosis no-key local fallback" width="49%" />
</p>

![Cleaning recommendations](assets/screenshots/data-cleaning.png)

### Reports and analysis history

![Persisted analysis history and report exports](assets/screenshots/reports-and-history.png)

## Features

- **Dataset ingestion:** CSV, JSON and XLSX uploads, content hashing for duplicate detection, and clearly labeled synthetic samples. Default upload limit is 25 MB.
- **Data profiling:** row and column counts, missingness, duplicate rows, inferred types, cardinality, descriptive numeric statistics and categorical frequencies.
- **Quality validation:** built-in checks plus dataset-scoped saved rules, including nulls, duplicates, uniqueness, email/date formats, ranges, regex, allowed values, freshness, referential integrity and column consistency.
- **Quality score:** a weighted average of passing record rates for applicable rules. It measures technical conformance to configured checks; it does not establish business correctness.
- **Statistical anomaly detection:** Z-score, modified Z-score and IQR methods for numeric columns.
- **Machine-learning anomaly detection:** Isolation Forest and Local Outlier Factor on numeric features, with median imputation and robust scaling.
- **Drift monitoring:** schema changes, numeric two-sample KS comparison, categorical Jensen–Shannon divergence and changes in missingness.
- **AI diagnosis (optional):** Gemini 2.0 Flash can explain structured findings when `GEMINI_API_KEY` is configured. Without a key, the application returns a local observed-facts summary. Dataset rows are not sent by default.
- **Cleaning workflow:** preview null/duplicate recommendations, approve supported numeric-median fills or exact duplicate removal, and write a separate cleaned CSV. The original stays unchanged.
- **History and reports:** persisted analysis runs, alert records, finding decisions, JSON/CSV/PDF exports and cleaning history.

## Technology stack

| Technology | Role in ANOFIND |
| --- | --- |
| Python 3.12 | Backend runtime and analysis services |
| FastAPI + Pydantic | HTTP API and request validation |
| Pandas + NumPy | File parsing, profiling, validation and numeric calculations |
| SciPy | Two-sample Kolmogorov–Smirnov test for numeric drift |
| scikit-learn | Isolation Forest, Local Outlier Factor, imputation and robust scaling |
| SQLAlchemy + SQLite | Local metadata, findings, rules, histories and analysis results |
| Next.js + React + TypeScript | Browser application and page routing |
| Recharts | Dashboard trend and dataset-health charts |
| Gemini API | Optional structured AI diagnosis via Gemini 2.0 Flash |

## Architecture

The browser UI calls a local FastAPI service. Dataset contents and cleaned outputs stay in local files; SQLite stores metadata and analysis results. The optional Gemini provider receives selected structured findings, not raw dataset rows by default.

```mermaid
flowchart LR
    Browser[Next.js App Router<br/>TypeScript UI] -->|JSON + multipart| API[FastAPI routes]
    API --> Services[Analysis services<br/>Pandas · NumPy · SciPy · scikit-learn]
    API --> DB[(SQLite<br/>metadata + results)]
    API --> Files[(Local files<br/>original + cleaned CSVs)]
    Services --> DB
    Services --> Files
    API --> AI[Diagnosis provider]
    AI -->|GEMINI_API_KEY set<br/>structured summary only| Gemini[Gemini 2.0 Flash]
    AI -->|no key| Fallback[Local observed-facts fallback]
```

Additional workflow and schema diagrams are in [`assets/architecture/`](assets/architecture/) and summarized in [Architecture](ARCHITECTURE.md).

## Detection methods and limits

- **Z-score** measures distance from the column mean in standard deviations. It is sensitive to skew and extreme values.
- **Modified Z-score** uses the median and median absolute deviation (MAD), making it less sensitive to extreme values than the ordinary Z-score. A zero MAD is guarded with a unit denominator.
- **IQR** flags values outside the 1.5 × IQR fences. The current implementation uses that standard fence; the request threshold does not change it.
- **Isolation Forest** isolates observations using randomized trees. ANOFIND uses a fixed random seed and 150 trees for repeatable runs; the contamination setting controls the expected flagged fraction.
- **Local Outlier Factor (LOF)** compares local density with nearby points. The neighbor count is bounded by available rows; scores depend on the selected feature space and sample composition.
- **Numeric drift** uses the two-sample Kolmogorov–Smirnov statistic and a p-value condition. **Categorical drift** uses Jensen–Shannon divergence. Missingness changes are checked separately. Statistical significance and effect size are reported separately where applicable.

All three anomaly methods operate on numeric columns. They do not learn a domain-specific definition of error. Drift tests can be sensitive to sample size, repeated comparisons and the chosen threshold; review the effect size and data context before acting.

## Installation

The app is designed for local development on macOS, including Apple Silicon. Docker is optional. Use Python 3.12 and a current Node.js 20, 22 or 24 LTS release supported by your installed Next.js version.

### 1. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -r requirements-ml.txt
python -m uvicorn app.main:app --reload
```

For an existing Conda Python 3.12 environment, activate it instead of creating `.venv`, then run the two `pip install` commands. Core dependencies include the statistical detectors; `requirements-ml.txt` adds scikit-learn for Isolation Forest and LOF.

The API listens on `http://127.0.0.1:8000`; its interactive docs are at <http://localhost:8000/docs>.

### 2. Frontend

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:3000>. The dashboard opens directly without registration or login.

### Optional configuration

The defaults use SQLite at `backend/anofind.db`, files under `backend/storage/`, a 25 MB upload limit and a frontend API URL of `http://localhost:8000/api`. `.env.example` documents the available values; the backend reads them from its process environment and does not automatically load a `.env` file. Export any overrides in the backend terminal before startup. To enable external explanations, set `GEMINI_API_KEY`; without it, AI diagnosis uses the local fallback.

The API is unauthenticated and intended for loopback use only. Keep Uvicorn on `127.0.0.1`; do not expose it to a public network.

## Usage

1. Open **Upload data** and choose a CSV, XLSX or JSON file, or load a synthetic sample.
2. Open the dataset and run an analysis to save a profile, standard checks, IQR findings and recommendations.
3. Use **Data profiling** and **Data quality** to inspect statistics and validation results.
4. Open **Anomaly detection** to run IQR, Z-score, modified Z-score, Isolation Forest or LOF.
5. Choose a reference and current dataset under **Drift monitoring** to compare distributions.
6. Review the **AI diagnosis** local summary or optional Gemini explanation.
7. Preview cleaning recommendations and approve supported changes to create a separate output.
8. Use **Reports** and **History** to inspect saved runs and export JSON, CSV or PDF.

## Demo

![ANOFIND demo](assets/demo/anofind-demo.gif)

[Watch or download the 70-second product demo](assets/demo/ANOFIND_PRODUCT_DEMO.mp4). It was recorded from the running application using synthetic samples and the real no-key AI fallback; there is no voiceover or background music.

## Sample data

Three small synthetic CSV files are included in [`data/samples/`](data/samples/): clean customer records, financial amounts with outliers, and mixed-quality retail data. The Upload page also creates synthetic clean, missing, duplicate, outlier, shifted and retail datasets on demand. These examples are for demonstration, not production decisions.

## Project structure

```text
backend/
  app/                 FastAPI routes, SQLAlchemy models and analysis services
  migrations/          Alembic schema migration
  tests/               API, migration and service checks
  requirements*.txt    Core, ML and development dependencies
frontend/
  app/                 Next.js routes and application styles
  components/          Shared navigation shell
  lib/                 API client
data/samples/          Small synthetic CSV examples
assets/
  screenshots/         Captures of the running application
  architecture/        Mermaid workflow and schema diagrams
  demo/                GIF and MP4 portfolio demo
```

## Documentation

- [User Guide](USER_GUIDE.md) — run the application and use the pages.
- [Code Guide](CODE_GUIDE.md) — source walkthrough, schema and service flow.
- [Learning Roadmap](MY_LEARNING_ROADMAP.md) — concepts and practice exercises.
- [Algorithms Explained](ALGORITHMS_EXPLAINED.md) — statistical and ML methods.
- [Architecture](ARCHITECTURE.md) — components, data flow and diagrams.
- [API Reference](API_REFERENCE.md) — endpoints and request examples.
- [Setup and Deployment](SETUP_AND_DEPLOYMENT.md) — configuration, local data and troubleshooting.
- [Interview Preparation](INTERVIEW_PREPARATION.md)

## Limitations and security

- This is a local single-user prototype with no authentication or authorization. Do not deploy the API on a public network as configured.
- Files are parsed into Pandas DataFrames in memory, and analysis is synchronous in one local process. The upload-size limit is a guardrail, not a guarantee that every file below it will fit in memory.
- Anomaly detection uses numeric features only. The results need review and are not automatic error labels.
- Gemini is optional and requires an API key. Enabling it sends structured finding summaries to Google; source rows are not sent by default.
- SQLite and local file storage are the default. Multi-user access, distributed workers, cloud object storage, authentication and production deployment controls are outside the current scope.

## Roadmap

- Add automated browser and API workflow tests to CI.
- Add configurable drift baselines and richer categorical/missingness visualization.
- Improve long-running analysis with background jobs and progress reporting.
- Add a portable database migration workflow and optional PostgreSQL support.
- Add deployment authentication, authorization and operational hardening before any hosted multi-user release.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, checks and contribution guidelines. Please keep examples synthetic and never include credentials or private datasets in issues or pull requests.

## Author

[Punnya Bhatnagar](https://github.com/Punnya16)

## License

ANOFIND is distributed under the [MIT License](LICENSE).
