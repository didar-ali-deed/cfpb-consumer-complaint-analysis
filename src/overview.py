"""Quick, sample-based overview of the complaint CSV source.

Run from the project root with: python -m src.overview
"""
import argparse
import json

import pandas as pd

from .config import discover_sources


def build_overview(raw_dir=None, sample_rows=10_000, encoding='utf-8-sig'):
    """Inspect source files and profile up to sample_rows from each CSV."""
    folder, files, inventory = discover_sources(raw_dir)
    samples = []
    for path in files:
        sample = pd.read_csv(
            path, nrows=sample_rows, dtype='string', keep_default_na=False,
            na_filter=False, encoding=encoding,
        )
        null_tokens = {'', 'NULL', 'null', 'NaN', 'nan', 'N/A'}
        missing = {
            column: int(sample[column].str.strip().isin(null_tokens).sum())
            for column in sample.columns
        }
        samples.append({
            'file': str(path.relative_to(folder)),
            'sample_rows': len(sample),
            'columns': list(sample.columns),
            'sample_dtypes': {column: str(dtype) for column, dtype in sample.dtypes.items()},
            'sample_missing_values': missing,
            'sample_duplicate_complaint_ids': (
                int(sample['Complaint ID'].duplicated().sum())
                if 'Complaint ID' in sample else None
            ),
        })
    return {
        'source_directory': str(folder),
        'files': inventory,
        'sample_size_per_csv': sample_rows,
        'samples': samples,
        'note': 'Sample-based counts only; run run_pipeline.py for full-dataset profiling.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', help='Raw data directory; uses automatic detection by default')
    parser.add_argument('--sample-rows', type=int, default=10_000, help='Rows sampled from each CSV')
    parser.add_argument('--encoding', default='utf-8-sig')
    args = parser.parse_args()
    if args.sample_rows <= 0:
        parser.error('--sample-rows must be positive')
    print(json.dumps(build_overview(args.raw_dir, args.sample_rows, args.encoding), indent=2))


if __name__ == '__main__':
    main()
