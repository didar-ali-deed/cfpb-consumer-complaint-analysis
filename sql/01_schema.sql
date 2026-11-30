-- The Python loader adds preserved source/derived fields to this stable core.
-- This file can also initialize an empty standalone analytical database.
CREATE TABLE complaints_clean (
 record_key INTEGER PRIMARY KEY,
 complaint_id TEXT,
 date_received TEXT, date_sent_to_company TEXT,
 company TEXT, product TEXT, sub_product TEXT, issue TEXT, sub_issue TEXT,
 state TEXT, zip_code TEXT, submitted_via TEXT, timely_response TEXT,
 company_response_to_consumer TEXT,
 received_year INTEGER, received_year_month TEXT,
 is_timely_response INTEGER CHECK(is_timely_response IN (0,1)),
 days_to_send_company INTEGER,
 has_narrative INTEGER CHECK(has_narrative IN (0,1)), has_public_response INTEGER,
 response_status TEXT, complaint_channel_group TEXT,
 invalid_date_received INTEGER, invalid_date_sent_to_company INTEGER,
 missing_complaint_id INTEGER, negative_days_to_send INTEGER,
 invalid_state INTEGER, invalid_zip_code INTEGER, unknown_timely_response INTEGER
);
-- Required during ingestion to enforce uniqueness across chunk boundaries.
CREATE UNIQUE INDEX uq_complaint_id ON complaints_clean(complaint_id) WHERE complaint_id IS NOT NULL;
CREATE TABLE dim_company(company_key INTEGER PRIMARY KEY, company TEXT);
CREATE TABLE dim_product(product_key INTEGER PRIMARY KEY, product TEXT, sub_product TEXT);
CREATE TABLE dim_issue(issue_key INTEGER PRIMARY KEY, issue TEXT, sub_issue TEXT);
CREATE TABLE dim_location(location_key INTEGER PRIMARY KEY, state TEXT, zip_code TEXT);
CREATE TABLE dim_date(date_key INTEGER PRIMARY KEY, date TEXT NOT NULL UNIQUE,
 year INTEGER, month_num INTEGER, year_month TEXT, quarter INTEGER);
CREATE TABLE fact_complaints(
 record_key INTEGER PRIMARY KEY REFERENCES complaints_clean(record_key),
 complaint_id TEXT,
 company_key INTEGER NOT NULL REFERENCES dim_company(company_key),
 product_key INTEGER NOT NULL REFERENCES dim_product(product_key),
 issue_key INTEGER NOT NULL REFERENCES dim_issue(issue_key),
 location_key INTEGER NOT NULL REFERENCES dim_location(location_key),
 received_date_key INTEGER REFERENCES dim_date(date_key),
 sent_date_key INTEGER REFERENCES dim_date(date_key),
 submitted_via TEXT, company_response_to_consumer TEXT,
 is_timely_response INTEGER CHECK(is_timely_response IN (0,1)),
 days_to_send_company INTEGER, has_narrative INTEGER, has_public_response INTEGER,
 response_status TEXT, complaint_channel_group TEXT, has_quality_flag INTEGER
);
