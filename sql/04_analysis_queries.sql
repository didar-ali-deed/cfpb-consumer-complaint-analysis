-- 01. How many complaints are available for reporting?
SELECT COUNT(*) AS total_complaints FROM fact_complaints;

-- 02. How does complaint volume vary by year (unknown dates kept separately)?
SELECT d.year, COUNT(*) total FROM fact_complaints f LEFT JOIN dim_date d ON d.date_key=f.received_date_key GROUP BY d.year;

-- 03. What is the monthly complaint trend?
SELECT * FROM vw_monthly_complaints ORDER BY year_month;

-- 04. Which ten products generate the largest complaint volumes?
SELECT * FROM vw_product_analysis ORDER BY total_complaints DESC LIMIT 10;

-- 05. Which issues drive the most complaints?
SELECT * FROM vw_issue_analysis ORDER BY total_complaints DESC LIMIT 10;

-- 06. Which companies receive the most complaints?
SELECT * FROM vw_company_performance ORDER BY total_complaints DESC LIMIT 20;

-- 07. What is the source-reported timely response rate and unknown count?
SELECT timely_responses,late_responses,unknown_timeliness,timely_response_pct FROM vw_complaint_overview;

-- 08. Which companies have low timeliness among at least 100 known responses?
SELECT company, COUNT(is_timely_response) known_responses, ROUND(100.0*AVG(is_timely_response),2) timely_pct
FROM fact_complaints JOIN dim_company USING(company_key)
GROUP BY company HAVING COUNT(is_timely_response)>=100 ORDER BY timely_pct LIMIT 20;

-- 09. What is each state's share of all complaint volume (not population adjusted)?
SELECT state,total_complaints,ROUND(100.0*total_complaints/NULLIF(SUM(total_complaints) OVER(),0),2) volume_pct FROM vw_state_analysis ORDER BY total_complaints DESC;

-- 10. How do submission channels compare?
SELECT * FROM vw_channel_analysis ORDER BY total_complaints DESC;

-- 11. What is month-over-month growth, including zero-volume calendar months?
WITH months AS (SELECT DISTINCT year_month FROM dim_date),
series AS (SELECT m.year_month,COALESCE(v.total_complaints,0) total FROM months m LEFT JOIN vw_monthly_complaints v USING(year_month)),
lagged AS (SELECT *,LAG(total) OVER(ORDER BY year_month) previous FROM series)
SELECT *,ROUND(100.0*(total-previous)/NULLIF(previous,0),2) mom_pct FROM lagged ORDER BY year_month;

-- 12. How do products rank by volume?
SELECT product,total_complaints,DENSE_RANK() OVER(ORDER BY total_complaints DESC) product_rank FROM vw_product_analysis;

-- 13. Which companies rank in the top three within each product?
WITH volumes AS (SELECT p.product,c.company,COUNT(*) total FROM fact_complaints f
JOIN dim_product p USING(product_key) JOIN dim_company c USING(company_key) GROUP BY p.product,c.company),
ranked AS (SELECT *,DENSE_RANK() OVER(PARTITION BY product ORDER BY total DESC) company_rank FROM volumes)
SELECT * FROM ranked WHERE company_rank<=3 ORDER BY product,company_rank;

-- 14. What is the running total over reporting months?
SELECT year_month,total_complaints,SUM(total_complaints) OVER(ORDER BY year_month ROWS UNBOUNDED PRECEDING) running_total FROM vw_monthly_complaints WHERE year_month IS NOT NULL;

-- 15. What is average valid dispatch time and how many negative intervals exist?
SELECT AVG(CASE WHEN days_to_send_company>=0 THEN days_to_send_company END) avg_dispatch_days,
SUM(CASE WHEN days_to_send_company<0 THEN 1 ELSE 0 END) negative_intervals FROM fact_complaints;

-- 16. What share of known narrative statuses contain a narrative?
SELECT SUM(has_narrative) narratives,COUNT(has_narrative) known_status,
100.0*SUM(has_narrative)/NULLIF(COUNT(has_narrative),0) narrative_pct FROM fact_complaints;

-- 17. What responses do companies provide?
SELECT * FROM vw_response_performance ORDER BY total_complaints DESC;

-- 18. How does volume compare with the same month last year?
SELECT a.year_month,a.total_complaints,b.total_complaints prior_year_total,
ROUND(100.0*(a.total_complaints-b.total_complaints)/NULLIF(b.total_complaints,0),2) yoy_pct
FROM vw_monthly_complaints a LEFT JOIN vw_monthly_complaints b
ON b.year_month=strftime('%Y-%m',date(a.year_month||'-01','-1 year')) WHERE a.year_month IS NOT NULL;

-- 19. Which ten known states have the highest complaint volume?
SELECT * FROM vw_state_analysis WHERE state IS NOT NULL ORDER BY total_complaints DESC LIMIT 10;

-- 20. Which product/issue combinations require the most operational attention?
SELECT p.product,i.issue,COUNT(*) total FROM fact_complaints f
JOIN dim_product p USING(product_key) JOIN dim_issue i USING(issue_key)
GROUP BY p.product,i.issue ORDER BY total DESC LIMIT 20;

-- 21. How are dispatch intervals distributed (descriptive buckets, not SLA targets)?
SELECT CASE WHEN days_to_send_company IS NULL THEN 'Unknown' WHEN days_to_send_company<0 THEN 'Flagged negative'
WHEN days_to_send_company=0 THEN 'Same day' WHEN days_to_send_company<=7 THEN '1-7 days' ELSE '8+ days' END dispatch_bucket,
COUNT(*) total FROM fact_complaints GROUP BY dispatch_bucket;

-- 22. What portion of retained complaints have at least one quality flag?
SELECT has_quality_flag,COUNT(*) total,100.0*COUNT(*)/SUM(COUNT(*)) OVER() pct FROM fact_complaints GROUP BY has_quality_flag;
