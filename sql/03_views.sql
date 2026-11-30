-- Rates use known source timeliness only. Dispatch averages exclude negative flagged values.
CREATE VIEW vw_complaint_overview AS SELECT COUNT(*) AS total_complaints,
 SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END) AS timely_responses,
 SUM(CASE WHEN is_timely_response=0 THEN 1 ELSE 0 END) AS late_responses,
 SUM(CASE WHEN is_timely_response IS NULL THEN 1 ELSE 0 END) AS unknown_timeliness,
 ROUND(100.0*SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END)/NULLIF(COUNT(is_timely_response),0),2) AS timely_response_pct,
 AVG(CASE WHEN days_to_send_company>=0 THEN days_to_send_company END) AS avg_days_to_send_company,
 SUM(has_narrative) AS complaints_with_narratives,
 COUNT(has_narrative) AS narrative_status_known
FROM fact_complaints;

CREATE VIEW vw_monthly_complaints AS SELECT d.year_month,
COUNT(*) AS total_complaints,
 SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END) AS timely_responses,
 SUM(CASE WHEN is_timely_response=0 THEN 1 ELSE 0 END) AS late_responses,
 SUM(CASE WHEN is_timely_response IS NULL THEN 1 ELSE 0 END) AS unknown_timeliness,
 ROUND(100.0*SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END)/NULLIF(COUNT(is_timely_response),0),2) AS timely_response_pct,
 AVG(CASE WHEN days_to_send_company>=0 THEN days_to_send_company END) AS avg_days_to_send_company,
 SUM(has_narrative) AS complaints_with_narratives,
 COUNT(has_narrative) AS narrative_status_known
FROM fact_complaints f LEFT JOIN dim_date d ON d.date_key=f.received_date_key GROUP BY d.year_month;

CREATE VIEW vw_company_performance AS SELECT d.company,
COUNT(*) AS total_complaints,
 SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END) AS timely_responses,
 SUM(CASE WHEN is_timely_response=0 THEN 1 ELSE 0 END) AS late_responses,
 SUM(CASE WHEN is_timely_response IS NULL THEN 1 ELSE 0 END) AS unknown_timeliness,
 ROUND(100.0*SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END)/NULLIF(COUNT(is_timely_response),0),2) AS timely_response_pct,
 AVG(CASE WHEN days_to_send_company>=0 THEN days_to_send_company END) AS avg_days_to_send_company,
 SUM(has_narrative) AS complaints_with_narratives,
 COUNT(has_narrative) AS narrative_status_known
FROM fact_complaints f JOIN dim_company d USING(company_key) GROUP BY d.company;

CREATE VIEW vw_product_analysis AS SELECT d.product,
COUNT(*) AS total_complaints,
 SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END) AS timely_responses,
 SUM(CASE WHEN is_timely_response=0 THEN 1 ELSE 0 END) AS late_responses,
 SUM(CASE WHEN is_timely_response IS NULL THEN 1 ELSE 0 END) AS unknown_timeliness,
 ROUND(100.0*SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END)/NULLIF(COUNT(is_timely_response),0),2) AS timely_response_pct,
 AVG(CASE WHEN days_to_send_company>=0 THEN days_to_send_company END) AS avg_days_to_send_company,
 SUM(has_narrative) AS complaints_with_narratives,
 COUNT(has_narrative) AS narrative_status_known
FROM fact_complaints f JOIN dim_product d USING(product_key) GROUP BY d.product;

CREATE VIEW vw_issue_analysis AS SELECT d.issue,
COUNT(*) AS total_complaints,
 SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END) AS timely_responses,
 SUM(CASE WHEN is_timely_response=0 THEN 1 ELSE 0 END) AS late_responses,
 SUM(CASE WHEN is_timely_response IS NULL THEN 1 ELSE 0 END) AS unknown_timeliness,
 ROUND(100.0*SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END)/NULLIF(COUNT(is_timely_response),0),2) AS timely_response_pct,
 AVG(CASE WHEN days_to_send_company>=0 THEN days_to_send_company END) AS avg_days_to_send_company,
 SUM(has_narrative) AS complaints_with_narratives,
 COUNT(has_narrative) AS narrative_status_known
FROM fact_complaints f JOIN dim_issue d USING(issue_key) GROUP BY d.issue;

CREATE VIEW vw_state_analysis AS SELECT d.state,
COUNT(*) AS total_complaints,
 SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END) AS timely_responses,
 SUM(CASE WHEN is_timely_response=0 THEN 1 ELSE 0 END) AS late_responses,
 SUM(CASE WHEN is_timely_response IS NULL THEN 1 ELSE 0 END) AS unknown_timeliness,
 ROUND(100.0*SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END)/NULLIF(COUNT(is_timely_response),0),2) AS timely_response_pct,
 AVG(CASE WHEN days_to_send_company>=0 THEN days_to_send_company END) AS avg_days_to_send_company,
 SUM(has_narrative) AS complaints_with_narratives,
 COUNT(has_narrative) AS narrative_status_known
FROM fact_complaints f JOIN dim_location d USING(location_key) GROUP BY d.state;

CREATE VIEW vw_channel_analysis AS SELECT submitted_via,
COUNT(*) AS total_complaints,
 SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END) AS timely_responses,
 SUM(CASE WHEN is_timely_response=0 THEN 1 ELSE 0 END) AS late_responses,
 SUM(CASE WHEN is_timely_response IS NULL THEN 1 ELSE 0 END) AS unknown_timeliness,
 ROUND(100.0*SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END)/NULLIF(COUNT(is_timely_response),0),2) AS timely_response_pct,
 AVG(CASE WHEN days_to_send_company>=0 THEN days_to_send_company END) AS avg_days_to_send_company,
 SUM(has_narrative) AS complaints_with_narratives,
 COUNT(has_narrative) AS narrative_status_known
FROM fact_complaints GROUP BY submitted_via;

CREATE VIEW vw_response_performance AS SELECT company_response_to_consumer,
COUNT(*) AS total_complaints,
 SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END) AS timely_responses,
 SUM(CASE WHEN is_timely_response=0 THEN 1 ELSE 0 END) AS late_responses,
 SUM(CASE WHEN is_timely_response IS NULL THEN 1 ELSE 0 END) AS unknown_timeliness,
 ROUND(100.0*SUM(CASE WHEN is_timely_response=1 THEN 1 ELSE 0 END)/NULLIF(COUNT(is_timely_response),0),2) AS timely_response_pct,
 AVG(CASE WHEN days_to_send_company>=0 THEN days_to_send_company END) AS avg_days_to_send_company,
 SUM(has_narrative) AS complaints_with_narratives,
 COUNT(has_narrative) AS narrative_status_known
FROM fact_complaints GROUP BY company_response_to_consumer;