# CFPB Consumer Complaint Analysis Project

## Project Overview

A reproducible Python and SQLite MIS pipeline built on the **real CFPB Consumer Complaint Database** present in this workspace. It produces a cleaned dataset, a relational analytical model, operational SQL views, summary exports, and a static Seaborn dashboard. No synthetic records are used.

## Business Problem

Help an MIS analyst monitor complaint trends, identify high-volume products and issues, compare company response patterns, and track source-reported timeliness while making data-quality limitations visible. Complaint volume alone does not measure customer satisfaction, market-adjusted risk, or verified wrongdoing.

## Dataset

The starter dataset is `data/raw/cfpb_complaints_sample.csv`, a 100,000-row, 27.5 MB CFPB complaint sample with the same 15 source columns as the original extract. It contains the first 100,000 rows in the supplied export, spans 2017-03-30 through 2026-09-22, and retains the source values and labels. This is a source-ordered subset, not a random or statistically representative sample. Its `Timely response?` labels are highly imbalanced (99,694 Yes and 306 No), so model metrics are exploratory and the No-class test results have limited precision. Put compatible raw CSV/CSV.GZ files in `data/raw/`, or override with `--raw-dir`; relative paths are resolved from the project root. Raw files are never modified by the pipeline.

The current extract contains 15 columns: Date received, Product, Sub-product, Issue, Sub-issue, Company public response, Company, State, ZIP code, Tags, Submitted via, Date sent to company, Company response to consumer, Timely response?, and Complaint ID. Narrative, consent, and consumer-disputed fields are absent. Availability is preserved in the profile and optional flags are null where information is unavailable.

All CSV/CSV.GZ files in the raw directory are read in sorted path order. Other files are inventoried, not interpreted as records. Multiple CSVs must be compatible complaint extracts; unrelated CSVs fail required-column checks. Do not place generated outputs inside the raw directory.

## Architecture

```text
Immutable CFPB CSV(s)
  → chunked profile + disk-backed duplicate tracking
  → conservative cleaning + date/quality flags + MIS features
  → per-chunk validation
  → clean CSV + SQLite cleaned table
  → dimensions + fact table + indexes + analytical views
  → database/row/key/query validation
  → quality report + analysis summary CSVs + Seaborn dashboard PNG
```

Profiling and transformation share one streaming pass. Exact duplicates and duplicate IDs are checked across all chunks and files. SQLite batch transactions and disk-backed tracking keep memory usage bounded.

## Project Structure

```text
data/raw/cfpb_complaints_sample.csv # compact CFPB starter dataset (100,000 rows)
src/
  __init__.py
  overview.py             # quick sample-based raw-data overview
  config.py
  profile_raw.py
  cleaning.py             # null, whitespace, and category normalization
  transforming.py         # date parsing, MIS features, and quality flags
  timeliness_ml.py        # time-aware ML training, evaluation, and scoring
  dashboard.py            # build a static dashboard from ETL summary exports
  clean_transform.py      # compatibility export for existing imports
  load_sqlite.py
  validate_etl.py
sql/
  01_schema.sql
  02_indexes.sql
  02_fact_indexes.sql
  03_views.sql
  04_analysis_queries.sql
data/processed/               # clean CSV, duplicate audit, eight summary CSVs
database/complaints_mis.db
models/                       # generated ML model artifact
logs/pipeline.log
reports/
  data_quality_report.md      # generated run results
  profile.json               # machine-readable profile and validation samples
  cfpb_dashboard.png         # static Python/Seaborn dashboard
tests/test_real_data.py
run_pipeline.py
requirements.txt
```

## ETL Process

The runner detects and inventories input files, checks headers, and reads 100,000 records per chunk as strings. It profiles raw values, fingerprints unchanged source fields, normalizes IDs, excludes exact duplicates and subsequent duplicate-ID versions, validates the retained chunk, and writes CSV/SQLite outputs. Exclusions are recorded with original source values and provenance in `duplicates_audit.csv`.

The loader then builds the star model, supporting indexes and eight views. Final checks reconcile raw/retained/excluded row counts, fact/clean counts, identifier uniqueness, SQLite integrity, and foreign keys. Every analysis query is executed and every view is sampled. The report includes the completed run's exact counts.

Generated database and large CSVs are built under `.building` names and replace published versions only after successful database validation. Failed intermediate files can remain for diagnosis and are replaced on the next run. Do not run two pipelines concurrently in this workspace. Reports/summary exports are generated artifacts; publishing the full set is not a single filesystem transaction. Close any application holding the output database before rerunning on Windows.

## Data Cleaning

- Normalize headers to snake_case; preserve unexpected extra columns; reject missing required `complaint_id`/`date_received` or colliding headers.
- Trim categorical whitespace, normalize documented null tokens, preserve narrative content and meaningful categorical spelling/case. Standardize state and recognized Yes/No-like fields.
- Keep complaint IDs and ZIP codes as text throughout. Do not infer missing leading ZIP digits.
- Parse ISO and US calendar dates. Retain original date strings alongside parsed dates and quality flags.
- Exclude exact source-record duplicates using SHA-256 fingerprints, then retain the first normalized non-null complaint ID in deterministic source order. This is a reproducible conflict policy, not an assertion that the first version is the newest or best. Review conflicting versions in the audit file.
- Retain missing-ID records and questionable dates/values, identified by a surrogate record key and quality flags.

## Data Quality

`reports/data_quality_report.md` shows raw and clean rows, duplicate counts, invalid values, missingness, transformations, and final validation. `reports/profile.json` includes file inventories, actual columns, ingestion dtypes, sample-inferred dtypes, per-file rows, bounded categorical cardinalities, and view examples. Raw duplicate-ID counts include exact duplicate rows; removal categories are mutually exclusive.

Flags cover missing IDs, missing/invalid received dates, invalid nonempty sent dates, negative dispatch intervals, unrecognized state codes, malformed postal-code patterns, and unknown timeliness labels. Questionable retained rows are never automatically deleted. Date missingness is also reported separately. Missingness before/after has different row populations when duplicates are removed.

## Feature Engineering

Received year/month/month number/quarter/year-month/day name, sent year/month, days to send to company, official timely-response indicator, source availability-aware presence flags, response status, channel grouping, provenance, and quality flags. `sent_month` is an unambiguous YYYY-MM period; `received_month` is a month name. Dispatch averages exclude negative intervals but retain zero-day intervals. No arbitrary SLA threshold is used.

## SQLite Data Model

- `complaints_clean`: cleaned source columns and engineered features; `record_key` primary key and unique non-null business IDs. Python extends the stable SQL schema for actual source columns.
- `dim_company`: company labels.
- `dim_product`: product/sub-product combinations.
- `dim_issue`: issue/sub-issue combinations.
- `dim_location`: state/ZIP combinations, including suppressed ZIP text.
- `dim_date`: continuous calendar covering valid received and sent dates.
- `fact_complaints`: one retained complaint, integer dimension keys, received/sent date keys, operational attributes and metrics.

Foreign keys are enabled during loading. Null business IDs remain flagged; null date foreign keys preserve records with invalid dates. Dimension indexes support null-safe joins. Business-ID uniqueness is enforced during ingestion; analytical indexes are built after bulk loading. Low-cardinality flags and channels do not receive unnecessary standalone indexes.

## SQL Analysis

`sql/04_analysis_queries.sql` contains 22 documented business questions with filters, grouping, HAVING, CASE, CTEs, joins, rankings, running totals, calendar-complete MoM changes, same-month YoY comparison, and safe percentage denominators. SQLite 3.25+ is required for window functions.

Eight `vw_*` views cover overall, monthly, company, product, issue, state, channel, and response-category performance. Timeliness percentages use known source Yes/No values; unknown counts remain visible. Views aggregate at query time and may take time on the full dataset. Generated summary CSVs provide fast portfolio/reporting entry points.

## Dashboard

The project includes a static dashboard generated with Python, Pandas, Matplotlib, and Seaborn. It summarizes complaint volume over time, leading products and issues, and source-reported response timeliness. The PNG is a snapshot for review and portfolio use.

![CFPB complaint analysis dashboard](reports/cfpb_dashboard.png)

After running the ETL pipeline, regenerate it with:

```powershell
python -m src.dashboard
```

The dashboard reads the generated `vw_*.csv` summary exports in `data/processed/` and writes `reports/cfpb_dashboard.png`.

## Machine Learning: Timeliness Risk Baseline

After the full ETL has created `data/processed/complaints_clean.csv`, install the updated requirements and train a baseline classifier:

```powershell
python -m pip install -r requirements.txt
python -m src.timeliness_ml train --sample-size 250000
```

The trainer streams the cleaned CSV and keeps a reproducible, bounded sample across the entire file. It predicts the source label `timely_response = No` using product, sub-product, issue, sub-issue, company, state, submission channel, and received year/month. It excludes sent dates, response fields, identifiers, and ZIP codes to avoid outcome leakage. Complaints on or after the median received date form a forward-in-time test set. The model is a class-weighted logistic-regression baseline; metrics and a ranked coefficient summary are written to `reports/timeliness_model_metrics.json`, and the model artifact is saved under `models/`.

Score the cleaned CSV (or another CSV with the same cleaned columns) in chunks:

```powershell
python -m src.timeliness_ml predict --input data/processed/complaints_clean.csv
```

Row-level results are written to `data/processed/timeliness_predictions.csv`. `not_timely_score` is a ranking score from a class-weighted model; it is not a calibrated probability or a causal estimate. Treat the model as an exploratory screening tool, not a judgment about a company or an individual complaint.

## How to Run

Use Python 3.10+ and sufficient free disk space for raw data, expanded CSV, database, temporary duplicate indexes, and replacement outputs. The 5.43 GB input produces larger combined outputs; tens of GB of free space are recommended. The runner is independent of the current working directory.

```powershell
python -m pip install -r requirements.txt
python -m src.overview --sample-rows 10000
python run_pipeline.py
```

The overview command samples each input CSV and prints its columns, inferred string dtypes, sample missing values, and duplicate complaint IDs. Its counts are sample-based; the full pipeline creates the complete profile and quality report. Cleaning and transformation logic is separated into `src/cleaning.py` and `src/transforming.py` and is used by the pipeline.

Optional configuration:

```powershell
python run_pipeline.py --chunksize 50000 --raw-dir complaints --encoding utf-8-sig
python -m compileall -q src run_pipeline.py
python -m unittest discover -s tests -v
```

Malformed CSV records and decoding errors fail the run instead of silently dropping rows. Inspect `logs/pipeline.log`, correct the configured source selection/encoding, and rerun. Invalid field values are flagged, not treated as parsing failures. CSV is the mandatory portable output; Parquet is intentionally optional and is not generated by this implementation even when PyArrow is installed.

Integration tests read 1,000 actual source records and use an isolated temporary database. They check text identifiers/ZIP codes, unavailable narrative semantics, fingerprints of replayed real rows, enforced ID uniqueness, all eight views, and all 22 analytical queries. They do not generate synthetic complaint records or alter the production outputs.

## Key Files

| File | Purpose |
|---|---|
| `data/processed/complaints_clean.csv` | Full cleaned analysis dataset |
| `data/processed/duplicates_audit.csv` | Excluded duplicates with original values and reasons |
| `database/complaints_mis.db` | Clean table, star model and views |
| `reports/data_quality_report.md` | Actual run metrics and quality decisions |
| `reports/profile.json` | Detailed profile and validation evidence |
| `reports/cfpb_dashboard.png` | Static complaint analysis dashboard |
| `src/dashboard.py` | Script to rebuild the dashboard from summary exports |
| `sql/04_analysis_queries.sql` | 22 executable analytical queries |
| `logs/pipeline.log` | Chunk progress, final status and exceptions |

## Technologies

Python, Pandas, NumPy, Matplotlib, Seaborn, scikit-learn, built-in sqlite3, SQL, SQLite, CSV, and logging. No synthetic data generator is required.
# cfpb-consumer-complaint-analysis
