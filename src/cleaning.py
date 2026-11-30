"""Conservative cleaning helpers for CFPB complaint data."""
import pandas as pd

NULL_TOKENS = ['', 'NULL', 'null', 'NaN', 'nan', 'N/A']


def clean_data(raw, standard_columns):
    """Trim categorical values and normalize documented null and Yes/No values."""
    frame = raw.copy()
    for col in frame.columns:
        if col == 'consumer_complaint_narrative':
            # Preserve narrative text, including internal whitespace and literal NA tokens.
            frame[col] = frame[col].mask(frame[col].str.strip().eq(''), pd.NA)
        else:
            frame[col] = frame[col].str.strip().replace(NULL_TOKENS, pd.NA)
    for col in standard_columns:
        if col not in frame:
            frame[col] = pd.Series(pd.NA, index=frame.index, dtype='string')
    for col in ['timely_response', 'consumer_disputed']:
        mapped = frame[col].str.lower().map({
            'yes': 'Yes', 'y': 'Yes', 'true': 'Yes',
            'no': 'No', 'n': 'No', 'false': 'No',
        })
        frame[col] = mapped.fillna(frame[col]).astype('string')
    frame['state'] = frame['state'].str.upper()
    return frame
