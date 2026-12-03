# Setup and deployment

ANOFIND is designed for local development. Authentication has been removed. Keep the API bound to `127.0.0.1`; do not expose this unauthenticated service to a public network.

## Requirements

- macOS on Apple Silicon or Intel, Windows, or Linux.
- Python 3.12.
- Node.js 20.19+, 22.13+, or 24+ (Next.js 16 and ESLint 10 runtime requirements).
- Approximately 2 GB free for dependencies, build output and local data; actual use varies by platform and retained files.

If Homebrew Python cannot create a virtual environment on macOS 26.0–26.2, the issue may be the Homebrew `pyexpat`/system Expat incompatibility. A Conda Python 3.12 environment is a practical alternative; see the User Guide troubleshooting section.

## First-time setup

In Terminal 1, from the repository root:

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-ml.txt
python -m uvicorn app.main:app --reload
```

`requirements-ml.txt` adds scikit-learn for Isolation Forest and LOF. To use only profiling, validation, statistical detectors, drift, reports and cleaning, install just `requirements.txt`.

In Terminal 2:

```sh
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>. The dashboard loads without an account. FastAPI docs are at <http://localhost:8000/docs>; health is <http://localhost:8000/api/health>. Stop either process with `Ctrl+C`.

For subsequent starts, activate the backend environment and run `python -m uvicorn app.main:app --reload`; then start the frontend with `npm run dev` from `frontend/`.

## Local data

When the backend is launched from `backend/`, SQLite defaults to `backend/anofind.db`; uploads and cleaned exports are placed below `backend/storage/`. Set `DATABASE_URL` or `ANOFIND_DATA_DIR` to choose another location. `UPLOAD_LIMIT_MB` defaults to 25. Git ignores database files, uploaded storage, build output, virtual environments and Python caches.

## Gemini (optional)

Without `GEMINI_API_KEY`, the AI page returns the findings locally and explains that external diagnosis is disabled. To enable Gemini, export the key in the backend terminal before startup:

```sh
export GEMINI_API_KEY="your-key"
```

The backend sends selected structured analysis summaries to Gemini, not the uploaded dataset rows by default. Review the [AI section in the User Guide](USER_GUIDE.md#h-ai-diagnosis) before enabling it.

## Existing database migration

On startup, ANOFIND detects the old authenticated SQLite schema. It makes a timestamped copy such as `anofind.pre-single-user-YYYYMMDDTHHMMSSffffffZ.db`, then rebuilds the tables using the new schema and copies every shared application column. The old `users` table and `owner_id` columns are omitted; dataset paths, analysis rows, report data, and other retained fields are copied. If copying fails, the original database is left in place. Keep the backup until you have reviewed the migrated application data.

The migration does not delete files under `storage/`. The existing database in this workspace was inspected before migration; it held one account and no datasets or analysis rows. New tables are initialized automatically from SQLAlchemy metadata. Alembic configuration and initial migration remain available for future schema work.

## Optional Docker setup

Docker Compose remains optional. It runs the same frontend and backend with SQLite and named data volumes; local development does not need Docker. `docker compose down -v` deletes those Compose volumes.

## Checks

```sh
cd backend
python -m pip install -r requirements-dev.txt
python -m pytest
cd ../frontend
npm run lint
npm run build
```

For API examples see [API Reference](API_REFERENCE.md). Larger files are parsed into Pandas DataFrames in memory; the 25 MB upload limit is a guardrail, not a promise that every dataset below the limit fits on a low-memory machine. Analysis is synchronous and uses one local process. Queue workers and cloud storage are outside the current local scope.
