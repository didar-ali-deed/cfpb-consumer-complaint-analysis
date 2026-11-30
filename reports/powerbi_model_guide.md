# Power BI model guide

Use `database/complaints_mis.db` as the authoritative relational output. Power BI Desktop can access SQLite through an installed compatible SQLite ODBC driver and a configured DSN (Get Data → ODBC). A SQLite driver is not bundled with this project. Alternatively, import `data/processed/complaints_clean.csv` as a single flat fact table, or the eight small `vw_*.csv` summary exports for a lightweight report. No PBIX is generated.

## Recommended star model

Import `fact_complaints`, `dim_company`, `dim_product`, `dim_issue`, `dim_location`, and `dim_date`. Avoid importing the large `complaints_clean` table as a second competing fact table; use it separately for detailed quality investigations or source text. One fact row represents one retained complaint record. Non-null `complaint_id` values are unique; records without a business ID remain identifiable by `record_key` and are flagged.

| Dimension primary key | Fact foreign key | Relationship |
|---|---|---|
| dim_company.company_key | company_key | One to many |
| dim_product.product_key | product_key | One to many |
| dim_issue.issue_key | issue_key | One to many |
| dim_location.location_key | location_key | One to many |
| dim_date.date_key | received_date_key | One to many, active |
| dim_date.date_key | sent_date_key | One to many, inactive |

Use single filter direction from each dimension to the fact. The primary reporting date is **Date received**. Convert `dim_date.date` to Date and mark `dim_date` as the date table. The dimension contains every day between the minimum and maximum valid received/sent dates. Use `USERELATIONSHIP` for sent-date measures, or a separate role-playing Sent Date dimension. Invalid received dates retain null date keys and appear in the blank/unknown reporting group. Dimension rows preserve actual null attribute combinations rather than inventing labels in the source data; display friendly “Unknown” labels in visuals if needed.

Product keys identify `(product, sub_product)` combinations; issue keys identify `(issue, sub_issue)` combinations; location keys identify `(state, zip_code)` combinations. A company key identifies its exact normalized source label; no unsupported legal-entity consolidation is attempted.

Keep `complaint_id` and ZIP codes as **Text**. All surrogate keys, year/month numbers, Boolean flags, and identifiers should default to **Do not summarize**. Do not sum percentages, averages, or date keys. When using summary exports, recalculate rates from sums of timely and late counts rather than averaging displayed percentages. Averages cannot be reaggregated without their non-null denominators; use the fact table for interactive dispatch averages.

## Suggested measures

```dax
Total Complaints = COUNTROWS(fact_complaints)
Timely Responses = CALCULATE([Total Complaints], fact_complaints[is_timely_response] = 1)
Late Responses = CALCULATE([Total Complaints], fact_complaints[is_timely_response] == 0)
Known Timeliness = [Timely Responses] + [Late Responses]
Timely Response % = DIVIDE([Timely Responses], [Known Timeliness])
Unknown Timeliness = [Total Complaints] - [Known Timeliness]
Companies = DISTINCTCOUNTNOBLANK(dim_company[company])
Products = DISTINCTCOUNTNOBLANK(dim_product[product])
States = DISTINCTCOUNTNOBLANK(dim_location[state])
Avg Days to Send Company =
    AVERAGEX(
        FILTER(fact_complaints,
            NOT ISBLANK(fact_complaints[days_to_send_company]) &&
            fact_complaints[days_to_send_company] >= 0),
        fact_complaints[days_to_send_company])
```

The strict `== 0` test avoids treating blank flags as late in DAX. Dimension count measures above describe the dimension inventory and respond to dimension filters; with single-direction relationships they do not automatically reflect a date-filtered fact population. For “active companies in the selected period”, use `COUNTROWS(FILTER(VALUES(dim_company[company]), NOT ISBLANK(dim_company[company]) && CALCULATE(COUNTROWS(fact_complaints)) > 0))`, with analogous measures for products and states.

Narratives are absent from the current raw extract. `has_narrative` is therefore null, and narrative rates should display unavailable rather than 0%. Timeliness comes only from CFPB's source response flag. Dispatch delay is not complaint resolution time. No SLA threshold is inferred.

## Dashboard pages

1. **Executive Overview:** total complaints, timely/late responses, known-denominator timely response %, unknown timeliness, companies, products, states, average dispatch days; monthly trend and quality coverage.
2. **Complaint Trends:** monthly volumes, running totals, MoM and same-month YoY; product and channel slicers. Clearly identify incomplete boundary months.
3. **Company Performance:** complaint volume, timeliness, response mix, dispatch delay; show denominators and avoid comparing small samples without context.
4. **Product & Issue Analysis:** product/sub-product drilldown, issue/sub-issue drilldown, high-volume combinations and company rankings within product.
5. **Geography Analysis:** state volumes and share; treat suppressed ZIP values as text and do not geocode them as complete postal codes.
6. **Response / Service Performance:** official timely/late/unknown split, response category distribution, dispatch intervals, negative/invalid date counts.

The database also exposes `vw_complaint_overview`, `vw_monthly_complaints`, `vw_company_performance`, `vw_product_analysis`, `vw_issue_analysis`, `vw_state_analysis`, `vw_channel_analysis`, and `vw_response_performance`. Import summary views independently; do not join them to the fact table and create ambiguous totals.

Complaint counts reflect submitted complaints, not company market share, population-adjusted risk, or independently verified misconduct. Interpret portfolio findings in that context.
