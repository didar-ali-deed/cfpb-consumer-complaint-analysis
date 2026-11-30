"""Blocking invariants and non-blocking source-quality flags."""
from pathlib import Path
def validate_chunk(frame):
    ids = frame['complaint_id'].dropna()
    if ids.duplicated().any():
        raise ValueError('Duplicate business identifiers escaped chunk deduplication')
    if (frame['days_to_send_company'].lt(0).fillna(False) & frame['negative_days_to_send'].ne(1)).any():
        raise ValueError('Negative dispatch intervals must be flagged')
    for col in frame.select_dtypes(include=['string', 'object']).columns:
        if frame[col].str.fullmatch(r'\s*', na=False).any():
            raise ValueError(f'Whitespace-only value escaped normalization: {col}')

def validate_database(con, stats):
    clean = con.execute('SELECT COUNT(*) FROM complaints_clean').fetchone()[0]
    fact = con.execute('SELECT COUNT(*) FROM fact_complaints').fetchone()[0]
    duplicate_ids = con.execute('SELECT COUNT(*) FROM (SELECT complaint_id FROM complaints_clean WHERE complaint_id IS NOT NULL GROUP BY complaint_id HAVING COUNT(*)>1)').fetchone()[0]
    fk = con.execute('PRAGMA foreign_key_check').fetchmany(10)
    integrity = con.execute('PRAGMA quick_check').fetchone()[0]
    if not clean == fact == stats['output_rows']:
        raise ValueError('Clean/fact/export counts differ')
    if stats['input_rows'] != clean + stats['exact_duplicates_removed'] + stats['duplicate_id_records_removed']:
        raise ValueError('Raw row reconciliation failed')
    if duplicate_ids != 0 or fk or integrity != 'ok':
        raise ValueError('SQLite integrity validation failed')
    views = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='view' ORDER BY name")]
    samples = {view: [dict(zip([d[0] for d in cursor.description], row)) for row in cursor.fetchmany(3)]
               for view in views for cursor in [con.execute(f'SELECT * FROM {view} LIMIT 3')]}
    queries = (Path(__file__).resolve().parents[1] / 'sql/04_analysis_queries.sql').read_text(encoding='utf-8')
    executed = 0
    for query in queries.split(';'):
        if query.strip():
            con.execute(query).fetchmany(3)
            executed += 1
    return {'clean_rows': clean, 'fact_rows': fact, 'duplicate_non_null_ids': duplicate_ids,
            'foreign_key_violations': fk, 'quick_check': integrity,
            'analysis_queries_executed': executed, 'view_samples': samples}
