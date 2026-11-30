# CFPB Data Quality Report

Generated from the complete real source dataset.

| Metric | Value |
|---|---:|
| input_rows | 100,000 |
| output_rows | 100,000 |
| exact_duplicates_removed | 0 |
| duplicate_id_records_removed | 0 |
| raw_duplicate_id_rows | 0 |
| flagged_rows | 30 |

## Source inventory

```json
[
  {
    "path": "cfpb_complaints_sample.csv",
    "bytes": 27537757,
    "type": ".csv"
  }
]
```

## Invalid values retained and flagged

```json
{
  "invalid_date_received": 0,
  "invalid_date_sent_to_company": 0,
  "missing_complaint_id": 0,
  "negative_days_to_send": 0,
  "invalid_state": 30,
  "invalid_zip_code": 0,
  "unknown_timely_response": 0
}
```

## Missingness

Counts refer to raw versus retained records; absent optional columns are unavailable.

| Column | Raw nulls | Clean nulls |
|---|---:|---:|
| company | 0 | 0 |
| company_public_response | 70872 | 70,872 |
| company_response_to_consumer | 0 | 0 |
| complaint_channel_group | Not in source | 0 |
| complaint_id | 0 | 0 |
| consumer_complaint_narrative | Not in source | 100,000 |
| consumer_consent_provided | Not in source | 100,000 |
| consumer_disputed | Not in source | 100,000 |
| date_received | 0 | 0 |
| date_received_raw | Not in source | 0 |
| date_sent_to_company | 0 | 0 |
| date_sent_to_company_raw | Not in source | 0 |
| days_to_send_company | Not in source | 0 |
| has_narrative | Not in source | 100,000 |
| has_public_response | Not in source | 0 |
| has_sub_issue | Not in source | 0 |
| has_sub_product | Not in source | 0 |
| invalid_date_received | Not in source | 0 |
| invalid_date_sent_to_company | Not in source | 0 |
| invalid_state | Not in source | 0 |
| invalid_zip_code | Not in source | 0 |
| is_timely_response | Not in source | 0 |
| issue | 0 | 0 |
| missing_complaint_id | Not in source | 0 |
| negative_days_to_send | Not in source | 0 |
| product | 0 | 0 |
| received_day_of_week | Not in source | 0 |
| received_month | Not in source | 0 |
| received_month_num | Not in source | 0 |
| received_quarter | Not in source | 0 |
| received_year | Not in source | 0 |
| received_year_month | Not in source | 0 |
| response_status | Not in source | 0 |
| sent_month | Not in source | 0 |
| sent_year | Not in source | 0 |
| source_file | Not in source | 0 |
| source_row | Not in source | 0 |
| state | 82 | 82 |
| sub_issue | 994 | 994 |
| sub_product | 0 | 0 |
| submitted_via | 0 | 0 |
| tags | 97788 | 97,788 |
| timely_response | 0 | 0 |
| unknown_timely_response | Not in source | 0 |
| zip_code | 123 | 123 |

## Profiling

All source columns are ingested as text to protect identifiers and ZIP codes. Sample-inferred dtypes, file row counts, and categorical cardinalities are in `profile.json`. Cardinalities count trimmed nonempty source labels, capped at 100,000 with explicit lower-bound indicators.

## Transformations and duplicate policy

- Snake-case headers; fail on header collisions and missing required ID/date columns. Preserve additional source fields.
- Trim non-narrative fields. Empty strings and explicit NULL/null/NaN/nan/N/A tokens become null. Literal NA is retained.
- Narratives retain original text; only entirely blank narratives become null. No company/product/issue case merging.
- State codes uppercase; recognized Yes/No-like values normalize. Unknown responses retain their source values and receive a flag.
- Dates accept ISO YYYY-MM-DD and US MM/DD/YYYY. Unparseable values become null, with original text and quality flags retained.
- Negative dispatch intervals and missing IDs remain in the dataset and are flagged. Null IDs use record_key for technical identity.
- Exact source-field duplicates use SHA-256 length-prefixed fingerprints (cryptographic collision risk is negligible).
- Remaining duplicate normalized IDs retain the first record by sorted file path and row order. No unsupported latest-version inference.
- Excluded rows, including conflicting versions, are preserved in `data/processed/duplicates_audit.csv` with source location and reason.
- Timeliness rates use only known official Yes/No responses. Dispatch days do not imply resolution time or an invented SLA.
- Unavailable narrative/other optional source fields generate null indicators, not fabricated zero values.

## Validation results

```json
{
  "clean_rows": 100000,
  "fact_rows": 100000,
  "duplicate_non_null_ids": 0,
  "foreign_key_violations": [],
  "quick_check": "ok",
  "analysis_queries_executed": 22
}
```

Source file size and modification timestamps unchanged: **True**.
Completed in 12.7 seconds. View samples and query execution counts are in `profile.json`.
