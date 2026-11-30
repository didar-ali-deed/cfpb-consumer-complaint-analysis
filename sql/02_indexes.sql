CREATE INDEX IF NOT EXISTS ix_company_name ON dim_company(company);
CREATE INDEX IF NOT EXISTS ix_product_name ON dim_product(product,sub_product);
CREATE INDEX IF NOT EXISTS ix_issue_name ON dim_issue(issue,sub_issue);
CREATE INDEX IF NOT EXISTS ix_location_name ON dim_location(state,zip_code);
CREATE INDEX IF NOT EXISTS ix_clean_received ON complaints_clean(date_received);
CREATE INDEX IF NOT EXISTS ix_fact_received ON fact_complaints(received_date_key);
CREATE INDEX IF NOT EXISTS ix_fact_company ON fact_complaints(company_key);
CREATE INDEX IF NOT EXISTS ix_fact_product ON fact_complaints(product_key);
CREATE INDEX IF NOT EXISTS ix_fact_issue ON fact_complaints(issue_key);
CREATE INDEX IF NOT EXISTS ix_fact_location ON fact_complaints(location_key);
-- Channel/timeliness have low cardinality: no speculative standalone indexes.
