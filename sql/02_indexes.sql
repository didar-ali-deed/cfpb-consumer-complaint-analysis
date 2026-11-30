CREATE INDEX IF NOT EXISTS ix_company_name ON dim_company(company);
CREATE INDEX IF NOT EXISTS ix_product_name ON dim_product(product,sub_product);
CREATE INDEX IF NOT EXISTS ix_issue_name ON dim_issue(issue,sub_issue);
CREATE INDEX IF NOT EXISTS ix_location_name ON dim_location(state,zip_code);
CREATE INDEX IF NOT EXISTS ix_clean_received ON complaints_clean(date_received);
-- Channel/timeliness have low cardinality: no speculative standalone indexes.
