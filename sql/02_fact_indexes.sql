CREATE INDEX IF NOT EXISTS ix_fact_received ON fact_complaints(received_date_key);
CREATE INDEX IF NOT EXISTS ix_fact_company ON fact_complaints(company_key);
CREATE INDEX IF NOT EXISTS ix_fact_product ON fact_complaints(product_key);
CREATE INDEX IF NOT EXISTS ix_fact_issue ON fact_complaints(issue_key);
CREATE INDEX IF NOT EXISTS ix_fact_location ON fact_complaints(location_key);
