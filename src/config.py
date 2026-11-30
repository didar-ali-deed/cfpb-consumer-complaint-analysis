from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / 'data' / 'processed'
DATABASE = ROOT / 'database' / 'complaints_mis.db'
REPORTS = ROOT / 'reports'
CHUNK_SIZE = 100_000
RAW_DIR_CANDIDATES = [ROOT / 'data' / 'raw']
STANDARD = ['date_received', 'product', 'sub_product', 'issue', 'sub_issue',
            'consumer_complaint_narrative', 'company_public_response', 'company',
            'state', 'zip_code', 'tags', 'consumer_consent_provided', 'submitted_via',
            'date_sent_to_company', 'company_response_to_consumer', 'timely_response',
            'consumer_disputed', 'complaint_id']
INTEGER_FIELDS = ['received_year', 'received_month_num', 'received_quarter', 'sent_year',
                  'days_to_send_company', 'is_timely_response', 'has_narrative',
                  'has_public_response', 'has_sub_product', 'has_sub_issue',
                  'invalid_date_received', 'invalid_date_sent_to_company',
                  'missing_complaint_id', 'negative_days_to_send', 'invalid_state',
                  'invalid_zip_code', 'unknown_timely_response', 'source_row']
DERIVED_TEXT = ['received_month', 'received_year_month', 'received_day_of_week',
                'sent_month', 'response_status', 'complaint_channel_group',
                'date_received_raw', 'date_sent_to_company_raw', 'source_file']

def snake(name):
    return re.sub(r'[^a-z0-9]+', '_', name.strip().lower()).strip('_')

def prepare_dirs():
    for directory in [PROCESSED, DATABASE.parent, REPORTS, ROOT / 'logs']:
        directory.mkdir(parents=True, exist_ok=True)

def discover_sources(raw_dir=None):
    if raw_dir:
        candidate = Path(raw_dir).expanduser()
        if not candidate.is_absolute():
            candidate = ROOT / candidate
        folder = candidate.resolve()
        if not folder.is_dir():
            raise FileNotFoundError(f'Raw data directory does not exist: {folder}')
    else:
        folder = next((path for path in RAW_DIR_CANDIDATES if path.is_dir()), None)
        if folder is None:
            names = ', '.join(str(path.relative_to(ROOT)) for path in RAW_DIR_CANDIDATES)
            raise FileNotFoundError(
                f'Raw folder not found. Place CSV data in one of: {names}, or supply --raw-dir PATH.'
            )
    inventory = [{'path': str(p.relative_to(folder)), 'bytes': p.stat().st_size,
                  'type': ''.join(p.suffixes)} for p in sorted(folder.rglob('*')) if p.is_file()]
    files = [p for p in sorted(folder.rglob('*')) if p.is_file() and
             (p.name.lower().endswith('.csv') or p.name.lower().endswith('.csv.gz'))]
    if not files:
        raise FileNotFoundError(f'No CSV or CSV.GZ dataset found in {folder}; inventory: {inventory}')
    return folder, files, inventory
