"""Vectorized, conservative CFPB normalization and MIS features."""
import pandas as pd
from .config import STANDARD, INTEGER_FIELDS

NULL_TOKENS = ['', 'NULL', 'null', 'NaN', 'nan', 'N/A']
STATES = set('AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY AS GU MP PR VI AA AE AP FM MH PW'.split())

def transform(raw, available):
    frame = raw.copy()
    for col in frame.columns:
        if col == 'consumer_complaint_narrative':
            # Preserve narrative text, including internal whitespace and literal NA tokens.
            frame[col] = frame[col].mask(frame[col].str.strip().eq(''), pd.NA)
        else:
            frame[col] = frame[col].str.strip().replace(NULL_TOKENS, pd.NA)
    for col in STANDARD:
        if col not in frame:
            frame[col] = pd.Series(pd.NA, index=frame.index, dtype='string')
    for col in ['timely_response', 'consumer_disputed']:
        mapped = frame[col].str.lower().map({'yes': 'Yes', 'y': 'Yes', 'true': 'Yes',
                                           'no': 'No', 'n': 'No', 'false': 'No'})
        frame[col] = mapped.fillna(frame[col]).astype('string')
    frame['state'] = frame['state'].str.upper()
    dates = {}
    for col in ['date_received', 'date_sent_to_company']:
        frame[col + '_raw'] = frame[col]
        value = pd.to_datetime(frame[col], format='%Y-%m-%d', errors='coerce')
        fallback = value.isna() & frame[col].notna()
        value.loc[fallback] = pd.to_datetime(frame.loc[fallback, col], format='%m/%d/%Y', errors='coerce')
        dates[col] = value
        frame['invalid_' + col] = (value.isna() & (frame[col].notna() | (col == 'date_received'))).astype('Int64')
        frame[col] = value.dt.strftime('%Y-%m-%d').astype('string')
    received, sent = dates['date_received'], dates['date_sent_to_company']
    frame['received_year'] = received.dt.year.astype('Int64')
    frame['received_month_num'] = received.dt.month.astype('Int64')
    frame['received_month'] = received.dt.month_name().astype('string')
    frame['received_quarter'] = received.dt.quarter.astype('Int64')
    frame['received_year_month'] = received.dt.strftime('%Y-%m').astype('string')
    frame['received_day_of_week'] = received.dt.day_name().astype('string')
    frame['sent_year'] = sent.dt.year.astype('Int64')
    frame['sent_month'] = sent.dt.strftime('%Y-%m').astype('string')
    frame['days_to_send_company'] = (sent - received).dt.days.astype('Int64')
    frame['is_timely_response'] = frame['timely_response'].map({'Yes': 1, 'No': 0}).astype('Int64')
    for target, source in [('has_narrative', 'consumer_complaint_narrative'),
                           ('has_public_response', 'company_public_response'),
                           ('has_sub_product', 'sub_product'), ('has_sub_issue', 'sub_issue')]:
        frame[target] = frame[source].notna().astype('Int64') if source in available else pd.Series(pd.NA, index=frame.index, dtype='Int64')
    frame['missing_complaint_id'] = frame['complaint_id'].isna().astype('Int64')
    frame['negative_days_to_send'] = frame['days_to_send_company'].lt(0).fillna(False).astype('Int64')
    frame['invalid_state'] = (frame['state'].notna() & ~frame['state'].isin(STATES)).astype('Int64')
    frame['invalid_zip_code'] = (frame['zip_code'].notna() & ~frame['zip_code'].str.fullmatch(r'(?:\d{5}|\d{5}-\d{4}|[0-9Xx*]{5})', na=False)).astype('Int64')
    frame['unknown_timely_response'] = (frame['timely_response'].notna() & frame['is_timely_response'].isna()).astype('Int64')
    response = frame['company_response_to_consumer']
    frame['response_status'] = response.where(response.notna(), 'Unknown')
    frame.loc[response.str.startswith('Closed', na=False), 'response_status'] = 'Closed'
    frame['complaint_channel_group'] = frame['submitted_via'].str.lower().map({
        'web': 'Digital', 'email': 'Digital', 'phone': 'Phone', 'postal mail': 'Mail',
        'fax': 'Fax', 'referral': 'Referral'}).fillna('Other / Unknown').astype('string')
    for col in INTEGER_FIELDS:
        if col in frame:
            frame[col] = frame[col].astype('Int64')
    return frame
