"""Integration checks on actual source records; no fabricated complaint data."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
import pandas as pd

from src.config import discover_sources, snake
from src.clean_transform import transform
from src.load_sqlite import connect, initialize, insert_frame, build_model
from src.validate_etl import validate_chunk, validate_database
from run_pipeline import fingerprints


class RealDataIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, files, _ = discover_sources()
        cls.path = files[0]
        cls.source_stat = (cls.path.stat().st_size, cls.path.stat().st_mtime_ns)
        cls.raw = pd.read_csv(cls.path, nrows=1000, dtype='string', na_filter=False,
                              encoding='utf-8-sig')
        cls.raw.columns = [snake(c) for c in cls.raw.columns]

    def test_real_records_transform_and_provenance(self):
        clean = transform(self.raw, set(self.raw.columns))
        validate_chunk(clean)
        self.assertEqual(len(clean), len(self.raw))
        pd.testing.assert_series_equal(clean['complaint_id'], self.raw['complaint_id'].str.strip())
        pd.testing.assert_series_equal(clean['zip_code'].fillna(''), self.raw['zip_code'].str.strip())
        if 'consumer_complaint_narrative' not in self.raw:
            self.assertTrue(clean['has_narrative'].isna().all())
        self.assertEqual(self.source_stat, (self.path.stat().st_size,self.path.stat().st_mtime_ns))

    def test_replayed_real_rows_have_identical_fingerprints(self):
        # Overlapping source slices simulate real records repeated across chunks.
        first = fingerprints(self.raw.iloc[:600])
        second = fingerprints(self.raw.iloc[500:])
        self.assertEqual(set(first.tail(100)), set(second.head(100)))
        self.assertEqual(int(second.isin(set(first)).sum()), 100)
        pd.testing.assert_series_equal(fingerprints(self.raw), fingerprints(self.raw[self.raw.columns[::-1]]))

    def test_sql_model_queries_and_unique_constraint(self):
        clean = transform(self.raw, set(self.raw.columns))
        clean = clean.drop_duplicates(subset='complaint_id')
        with tempfile.TemporaryDirectory() as directory:
            con = connect(Path(directory) / 'real_sample.db')
            try:
                initialize(con, list(clean.columns))
                insert_frame(con, clean)
                with self.assertRaises(sqlite3.IntegrityError):
                    insert_frame(con, clean.iloc[:1])
                build_model(con)
                result = validate_database(con, {'input_rows':len(clean),'output_rows':len(clean),
                                                 'exact_duplicates_removed':0,'duplicate_id_records_removed':0})
                self.assertEqual(result['analysis_queries_executed'],22)
                self.assertEqual(result['fact_rows'], len(clean))
                self.assertEqual(len(result['view_samples']),8)
                self.assertEqual(con.execute('SELECT COUNT(*) FROM fact_complaints WHERE company_key IS NULL').fetchone()[0],0)
            finally:
                con.close()


if __name__ == '__main__':
    unittest.main()
