"""Streaming profile collected in the ETL pass, without another full raw scan."""
from collections import Counter
import pandas as pd

class RawProfile:
    def __init__(self):
        self.rows = 0
        self.nulls = Counter()
        self.cardinality = {}
        self.capped = set()
        self.file_rows = Counter()
        self.columns = {}
        self.sample_dtypes = {}

    def add(self, frame, file_name):
        self.rows += len(frame)
        self.file_rows[file_name] += len(frame)
        self.columns[file_name] = list(frame.columns)
        for col in frame.columns:
            stripped = frame[col].str.strip()
            self.nulls[col] += int(stripped.isin(['', 'NULL', 'null', 'NaN', 'nan', 'N/A']).sum())
            if col in ['complaint_id', 'consumer_complaint_narrative', 'zip_code'] or col.startswith('date_'):
                continue
            values = self.cardinality.setdefault(col, set())
            if col not in self.capped:
                values.update(stripped[stripped.ne('')].unique())
                if len(values) > 100_000:
                    self.cardinality[col] = set(sorted(values)[:100_000])
                    self.capped.add(col)

    def result(self):
        return {'rows': self.rows, 'rows_by_file': dict(self.file_rows),
                'columns_by_file': self.columns, 'read_dtype': 'All source fields read as strings; no float identifiers.',
                'sample_inferred_dtypes': self.sample_dtypes, 'null_counts_before': dict(self.nulls),
                'categorical_cardinalities': {k: {'count': len(v), 'lower_bound': k in self.capped}
                                            for k, v in self.cardinality.items()}}
