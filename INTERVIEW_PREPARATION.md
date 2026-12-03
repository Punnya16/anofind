# ANOFIND Interview Preparation

## A concise project explanation

ANOFIND is a local data-quality and anomaly-analysis application. A Next.js UI calls FastAPI; SQLAlchemy stores dataset metadata and analysis summaries in SQLite while original files remain local. Pandas/NumPy implement profiling, validation and statistical detectors; optional scikit-learn runs Isolation Forest and LOF; SciPy supplies the numeric KS drift test. Analysis runs, alerts, rule settings, decisions, AI summaries and cleaning history are persisted for reports. The service is intentionally single-user and unauthenticated for local use, so it should stay bound to localhost.

## Likely questions

**Q: How do you prevent a duplicate upload?**  
A: The ingestion service reads within the configured size cap, computes a SHA-256 digest, stores with a content-addressed path, then checks dataset metadata for the digest before registering a duplicate. The original filename is metadata, not a filesystem path.

**Q: How does your quality score work?**  
A: Each applicable rule reports a failed-record fraction and weight. The score is the weighted mean of passing fractions multiplied by 100; inapplicable checks are excluded. It is rule conformance, not a measure of business truth.

**Q: Compare Z-score and IQR.**  
A: Z-score uses mean and population standard deviation, so extremes and skew can affect it. IQR uses quartiles and fences at Q1−1.5×IQR and Q3+1.5×IQR, so it is robust to a few extremes. Modified Z-score uses median absolute deviation.

**Q: How do Isolation Forest and LOF differ?**  
A: Isolation Forest uses random partitions to isolate observations; LOF compares a point's local density with its neighbors. The code median-imputes and robust-scales numeric features. Their scores are method-specific ranking signals, not calibrated probabilities.

**Q: Is there an ensemble detector?**  
A: No. The UI runs one selected detector per request, and the code persists its findings. Comparing outputs across algorithms is currently a human task.

**Q: What does your drift result mean?**  
A: Numeric columns use KS statistic and p-value, categorical columns use Jensen–Shannon divergence, and missingness/schema changes are reported separately. Statistical significance and effect size are distinct; a shift may not be harmful.

**Q: Why is dataset data outside SQLite?**  
A: The database stores metadata and compact JSON results; original tabular files stay in the filesystem. This avoids storing a second copy of all rows in SQL, and SHA-256 paths make file lookup deterministic.

**Q: How does cleaning preserve source data?**  
A: Preview is read-only. Apply supports numeric median fill and exact duplicate removal, then writes a new CSV and a history row. It never overwrites the uploaded file.

**Q: What goes to Gemini?**  
A: Only a structured, bounded summary of selected findings is sent. No key is required for other features. Production use would also need explicit consent, stronger provider-output validation, timeout/retry policy and privacy review.

**Q: Is this ready to expose publicly?**  
A: No. It is a local single-user prototype with no authentication or authorization. Before network exposure, it needs a security boundary, user identity/authorization, deployment hardening, durable object storage, background jobs and operational controls.

**Q: What happens on a legacy authenticated database?**  
A: Startup makes a timestamped backup, copies shared application columns into a schema built from current SQLAlchemy metadata, omits the user table and `owner_id`, verifies foreign keys and only then replaces the SQLite file. File storage is left untouched.

## Study path

Use [MY_LEARNING_ROADMAP.md](MY_LEARNING_ROADMAP.md) for the ten-level practice sequence. See [CODE_GUIDE.md](CODE_GUIDE.md) for actual code paths and [API_REFERENCE.md](API_REFERENCE.md) for the current endpoint contracts.
