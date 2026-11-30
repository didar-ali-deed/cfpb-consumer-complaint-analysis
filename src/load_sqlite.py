"""SQLite bulk loading and a compact star model."""
import sqlite3
import pandas as pd
from .config import ROOT, INTEGER_FIELDS

def connect(path):
    con = sqlite3.connect(path)
    con.execute('PRAGMA foreign_keys=ON')
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('PRAGMA synchronous=NORMAL')
    con.execute('PRAGMA cache_size=-131072')
    con.execute('PRAGMA temp_store=FILE')
    return con

def quote(name):
    return '"' + name.replace('"', '""') + '"'

def initialize(con, columns):
    con.executescript((ROOT / 'sql/01_schema.sql').read_text(encoding='utf-8'))
    existing = {row[1] for row in con.execute('PRAGMA table_info(complaints_clean)')}
    for col in columns:
        if col not in existing:
            kind = 'INTEGER' if col in INTEGER_FIELDS else 'TEXT'
            con.execute(f'ALTER TABLE complaints_clean ADD COLUMN {quote(col)} {kind}')
    con.commit()

def insert_frame(con, frame):
    sql = f'INSERT INTO complaints_clean ({",".join(map(quote, frame.columns))}) VALUES ({",".join("?" for _ in frame.columns)})'
    values = frame.astype(object).where(frame.notna(), None)
    with con:
        con.executemany(sql, values.itertuples(index=False, name=None))

def build_model(con):
    with con:
        for table, columns in [('company', ['company']), ('product', ['product', 'sub_product']),
                               ('issue', ['issue', 'sub_issue']), ('location', ['state', 'zip_code'])]:
            cols = ','.join(columns)
            con.execute(f'INSERT INTO dim_{table} ({cols}) SELECT DISTINCT {cols} FROM complaints_clean')
        con.execute('''WITH dates AS (
            SELECT date_received AS date FROM complaints_clean WHERE date_received IS NOT NULL
            UNION SELECT date_sent_to_company FROM complaints_clean WHERE date_sent_to_company IS NOT NULL
        ), bounds AS (SELECT MIN(date) lo, MAX(date) hi FROM dates),
        calendar(date) AS (SELECT lo FROM bounds WHERE lo IS NOT NULL UNION ALL
            SELECT date(date, '+1 day') FROM calendar, bounds WHERE date < hi)
        INSERT INTO dim_date(date_key, date, year, month_num, year_month, quarter)
        SELECT CAST(REPLACE(date, '-', '') AS INTEGER), date,
            CAST(strftime('%Y',date) AS INTEGER), CAST(strftime('%m',date) AS INTEGER),
            strftime('%Y-%m',date), (CAST(strftime('%m',date) AS INTEGER)+2)/3 FROM calendar''')
    # Natural-key indexes make the following fact-table joins efficient.
    con.executescript((ROOT / 'sql/02_indexes.sql').read_text(encoding='utf-8'))
    with con:
        con.execute('''INSERT INTO fact_complaints
            SELECT c.record_key, c.complaint_id, co.company_key, p.product_key,
                   i.issue_key, l.location_key, dr.date_key, ds.date_key,
                   c.submitted_via, c.company_response_to_consumer, c.is_timely_response,
                   c.days_to_send_company, c.has_narrative, c.has_public_response,
                   c.response_status, c.complaint_channel_group,
                   CASE WHEN c.invalid_date_received+c.invalid_date_sent_to_company+
                     c.missing_complaint_id+c.negative_days_to_send+c.invalid_state+
                     c.invalid_zip_code+c.unknown_timely_response > 0 THEN 1 ELSE 0 END
            FROM complaints_clean c
            JOIN dim_company co ON co.company IS c.company
            JOIN dim_product p ON p.product IS c.product AND p.sub_product IS c.sub_product
            JOIN dim_issue i ON i.issue IS c.issue AND i.sub_issue IS c.sub_issue
            JOIN dim_location l ON l.state IS c.state AND l.zip_code IS c.zip_code
            LEFT JOIN dim_date dr ON dr.date=c.date_received
            LEFT JOIN dim_date ds ON ds.date=c.date_sent_to_company''')
    # Build fact indexes once the bulk insert has finished.
    con.executescript((ROOT / 'sql/02_fact_indexes.sql').read_text(encoding='utf-8'))
    con.executescript((ROOT / 'sql/03_views.sql').read_text(encoding='utf-8'))
    con.execute('ANALYZE')
    con.commit()
