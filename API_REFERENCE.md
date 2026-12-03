# ANOFIND API Reference

Base URL: `http://localhost:8000/api`. Every route is available without an account or token. Run the app locally; do not expose this unauthenticated API to a public network. FastAPI's live OpenAPI page is <http://localhost:8000/docs>. JSON errors normally have `{"detail":"..."}`.

## Health and datasets

| Method and URL | Purpose / function | Request example | Response example | Common errors |
|---|---|---|---|---|
| `GET /health` | Liveness (`health`) | none | `{"status":"ok","service":"ANOFIND"}` | none expected |
| `GET /datasets` | List datasets (`list_datasets`) | none | `[{"id":1,"name":"customers","row_count":100,"column_count":4,"latest_score":92.5}]` | 500 on DB failure |
| `POST /datasets/upload` | Store and register an upload (`upload_dataset`), multipart fields `file` and optional `name` | `curl -F 'file=@customers.csv' -F 'name=Customers' .../datasets/upload` | `{"id":1,"name":"Customers","filename":"customers.csv","row_count":100,"column_count":4,"columns":["id","email"],"duplicate":false}` | 400 parse/empty columns; 413 over size limit; 415 unsupported extension |
| `POST /datasets/demo/{kind}` | Generate synthetic dataset (`add_demo`); kinds: `clean`, `missing`, `duplicates`, `outliers`, `shifted`, `retail` | `POST /datasets/demo/outliers` | `{"id":2,"name":"Demo: Outliers","is_demo":true,"row_count":300,...}` | 404 unknown kind |
| `GET /datasets/{dataset_id}` | Dataset metadata (`dataset_detail`) | `/datasets/1` | `{"id":1,"name":"Customers","row_count":100,"column_count":4,"columns":[...],...}` | 404 unknown ID |
| `GET /datasets/{dataset_id}/preview?limit=50` | First 1–200 rows (`dataset_preview`) | `/datasets/1/preview?limit=10` | `{"columns":["id","email"],"rows":[{"id":1,"email":"a@example.com"}]}` | 404 unknown ID; file parse/read error |
| `GET /datasets/{dataset_id}/profile` | Full profile (`profile`) | `/datasets/1/profile` | `{"row_count":100,"column_count":4,"completeness_pct":98.5,"columns":[...]}` | 404 unknown ID; file read error |
| `POST /datasets/{dataset_id}/analyze` | Profile + default validation + IQR findings, persist run (`analyze`) | `POST /datasets/1/analyze` | `{"id":4,"status":"completed","quality_score":92.5,"profile":{...},"validation":[...],"anomalies":[...],"recommendations":[...]}` | 404 unknown ID; file/analysis error |

## Quality, anomalies and drift

| Method and URL | Purpose / function | Request example | Response example | Common errors |
|---|---|---|---|---|
| `POST /datasets/{dataset_id}/validate` | Run supplied rules or enabled saved/default rules (`run_validation`) | `{"rules":[{"name":"Age floor","type":"min","column":"age","value":0,"weight":1}]}` | `{"analysis_id":5,"quality_score":98.0,"results":[{"name":"Age floor","applicable":true,"failed_count":2,"total_count":100,...}],"score_definition":"Weighted average..."}` | 404 dataset; invalid rule config is non-applicable or validation error |
| `POST /datasets/{dataset_id}/anomalies` | Run one detector (`detect`) | `{"method":"lof","threshold":3,"contamination":0.05,"neighbors":20}` | `{"analysis_id":6,"method":"lof","count":2,"findings":[{"id":1,"row_index":7,"score":1.8,...}],"note":"A detector flags..."}` | 404 dataset; 400 unknown method; 500/missing optional scikit-learn for ML methods |
| `POST /drift/compare` | Compare distributions and persist result (`drift`) | `{"reference_id":1,"current_id":2,"threshold":0.1}` | `{"reference":{"id":1,"name":"Baseline"},"current":{"id":2,"name":"Current"},"schema_changes":{"added":[],"removed":[]},"columns":[...],"drifted_columns":["spend"]}` | 400 same dataset; 404 unknown ID; file/statistics errors |
| `PATCH /anomalies/{finding_id}/decision` | Mark investigation status (`decide_finding`) | `{"decision":"false_positive"}` | `{"id":8,"decision":"false_positive"}` | 400 unsupported decision; 404 unknown finding |
| `GET /analysis/{run_id}/findings` | Findings with investigation decisions (`analysis_findings`) | `/analysis/6/findings` | `[{"id":1,"decision":"under_investigation","row_index":7,...}]` | 404 unknown run |

Valid finding decisions: `confirmed_issue`, `expected_variation`, `false_positive`, `under_investigation`. Detector methods: `iqr`, `zscore`, `modified_zscore`, `isolation_forest`, `lof`.

## Dashboard, history and alerts

| Method and URL | Purpose / function | Request example | Response example | Common errors |
|---|---|---|---|---|
| `GET /dashboard?days=30&dataset_id=1` | Aggregates datasets, runs, scores and alerts (`dashboard`) | Query parameters optional; `days` 1–365 | `{"dataset_count":2,"records_processed":500,"average_quality_score":94.2,"critical_issues":0,"warning_issues":1,"anomalies_detected":3,"drift_alerts":1,"recent_activity":[...],"analysis_trend":[...],"datasets":[...]}` | 422 invalid query value |
| `GET /analysis?limit=50` | Recent saved runs, max 200 (`history`) | `/analysis?limit=10` | `[{"id":6,"dataset_id":2,"dataset_name":"Current","status":"completed","quality_score":90,"anomaly_count":2,...}]` | none expected |
| `GET /analysis/{run_id}` | Persisted run detail (`get_analysis`) | `/analysis/6` | `{"id":6,"dataset_id":2,"status":"completed","quality_score":90,"profile":{...},"validation":[...],"anomalies":[...],"recommendations":[...]}` | 404 unknown run |
| `GET /alerts` | Latest 200 alerts (`alerts`) | none | `[{"id":2,"dataset_id":1,"severity":"warning","message":"...","resolved":false,...}]` | none expected |
| `POST /alerts/{alert_id}/resolve` | Resolve one alert (`resolve_alert`) | `POST /alerts/2/resolve` | `{"id":2,"resolved":true}` | 404 unknown alert |

## AI and reports

| Method and URL | Purpose / function | Request example | Response example | Common errors |
|---|---|---|---|---|
| `POST /ai/explain` | Explain bounded structured findings (`ai_explain`) | `{"analysis_id":6,"dataset_name":"Current","quality_score":90,"validation":[],"anomalies":[],"recommendations":[]}` | With no key: `{"available":false,"provider":"Gemini","message":"AI diagnosis is disabled...","observed_facts":{...},"hypotheses":[]}`. With key: `{"available":true,"provider":"Gemini","result":{"observed_facts":[],"hypotheses":[],"next_steps":[]}}` | 404 unknown run; provider failure returns `available:false` |
| `GET /reports/{run_id}.json` | Structured saved report (`report_json`) | `/reports/6.json` | `{"dataset":{"id":2,"name":"Current","is_demo":false},"analysis":{"id":6,"quality_score":90,"profile":{...},...}}` | 404 unknown run |
| `GET /reports/{run_id}.csv` | Flattened anomaly CSV (`report_csv`) | `/reports/6.csv` | CSV columns: `dataset,analysis_id,quality_score,finding_type,column,row_index,score,explanation` | 404 unknown run |
| `GET /reports/{run_id}.pdf` | Summary and first 25 findings (`report_pdf`) | `/reports/6.pdf` | `application/pdf` file stream | 404 unknown run; 501 if ReportLab is unavailable |

Without `GEMINI_API_KEY`, all non-AI features continue working. When configured, ANOFIND sends a selected summary, not source rows by default.

## Cleaning

| Method and URL | Purpose / function | Request example | Response example | Common errors |
|---|---|---|---|---|
| `GET /cleaning/{dataset_id}/preview` | Suggest changes and show first 20 rows (`cleaning_preview`) | `/cleaning/1/preview` | `{"dataset_id":1,"source_unchanged":true,"actions":[{"column":"age","operation":"fill_missing_numeric_median","affected_rows":2,...}],"preview_rows":[...]}` | 404 unknown dataset |
| `POST /cleaning/{dataset_id}/apply` | Apply selected numeric median fill and/or duplicate removal (`apply_cleaning`) | `{"actions":[{"column":"age","operation":"fill_missing_numeric_median"}]}` | `{"history_id":1,"rows":98,"columns":4,"steps":[...],"download_url":"/api/cleaning/1/export/1","source_unchanged":true}` | 400 unsupported action, invalid/all-empty numeric column, or no action; 404 dataset |
| `GET /cleaning/{dataset_id}/history` | Prior cleaned exports (`cleaning_history`) | `/cleaning/1/history` | `[{"id":1,"steps":[...],"created_at":"...","download_url":"/api/cleaning/1/export/1"}]` | 404 unknown dataset |
| `GET /cleaning/{dataset_id}/export/{history_id}` | Stream cleaned CSV (`export_cleaned`) | `/cleaning/1/export/1` | `text/csv` file stream | 404 missing history or output |

Cleaning never overwrites the original. The cleanup CLI only prunes generated cleaned files and is dry-run by default.

## Validation rules

| Method and URL | Purpose / function | Request example | Response example | Common errors |
|---|---|---|---|---|
| `GET /datasets/{dataset_id}/rules` | List dataset rules (`list_rules`) | `/datasets/1/rules` | `[{"id":1,"name":"Age floor","type":"min","config":{"value":0,...},"enabled":true}]` | 404 dataset |
| `POST /datasets/{dataset_id}/rules` | Create a rule (`create_rule`) | `{"name":"Age floor","type":"min","column":"age","config":{"value":0}}` | `{"id":1,"name":"Age floor","type":"min","config":{...},"enabled":true}` | 400 unsupported type, bad column, invalid comparison |
| `PATCH /datasets/{dataset_id}/rules/{rule_id}` | Rename, change config or enabled state (`update_rule`) | `{"enabled":false}` or `{"name":"Age floor","config":{"type":"min","column":"age","value":0}}` | `{"id":1,"name":"Age floor","type":"min","config":{...},"enabled":false}` | 400 invalid type/config; 404 dataset/rule |
| `DELETE /datasets/{dataset_id}/rules/{rule_id}` | Delete a rule (`delete_rule`) | `DELETE /datasets/1/rules/1` | HTTP `204 No Content` | 404 dataset/rule |

Rule type names: `not_null`, `no_duplicates`, `unique`, `min`, `max`, `range`, `string_length`, `regex`, `email`, `valid_date`, `freshness`, `allowed_values`, `referential_integrity`, `consistency_equals`. A rule config includes the `column` and type-specific fields such as `value`, `min`, `max`, `values`, `pattern`, `max_age_days`, or `other_column`.
