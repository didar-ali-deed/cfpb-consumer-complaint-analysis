"""Run the complete CFPB ETL with bounded-memory raw ingestion."""
import argparse
from collections import Counter
import hashlib
import json
import logging
from pathlib import Path
import sqlite3
import time
import pandas as pd
from src.config import ROOT, PROCESSED, DATABASE, REPORTS, CHUNK_SIZE, STANDARD, snake, prepare_dirs, discover_sources
from src.profile_raw import RawProfile
from src.transforming import transform_data
from src.load_sqlite import connect, initialize, insert_frame, build_model
from src.validate_etl import validate_chunk, validate_database

def fingerprints(raw):
    # Length-prefixed UTF-8 field encoding avoids delimiter ambiguity. Column names
    # distinguish differing schemas. SHA-256 permits disk-backed duplicate tracking.
    encoded = pd.Series('', index=raw.index, dtype='string')
    for col in sorted(raw.columns):
        values = raw[col]
        encoded = encoded + str(len(col)) + ':' + col + values.str.len().astype('string') + ':' + values
    return encoded.map(lambda value: hashlib.sha256(value.encode('utf-8')).hexdigest())

def write_report(profile, stats, validation, inventory, snapshots, elapsed):
    result = {'inventory': inventory, 'source_metadata_unchanged': snapshots, 'profile': profile.result(),
              'etl': dict(stats), 'validation': validation, 'elapsed_seconds': round(elapsed, 2)}
    (REPORTS / 'profile.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    lines = ['# CFPB Data Quality Report', '', 'Generated from the complete real source dataset.', '',
             '| Metric | Value |', '|---|---:|']
    for key in ['input_rows', 'output_rows', 'exact_duplicates_removed', 'duplicate_id_records_removed', 'raw_duplicate_id_rows', 'flagged_rows']:
        lines.append(f'| {key} | {stats.get(key, 0):,} |')
    lines += ['', '## Source inventory', '', '```json', json.dumps(inventory, indent=2), '```',
              '', '## Invalid values retained and flagged', '', '```json', json.dumps(stats['quality_flags'], indent=2), '```',
              '', '## Missingness', '', 'Counts refer to raw versus retained records; absent optional columns are unavailable.', '',
              '| Column | Raw nulls | Clean nulls |', '|---|---:|---:|']
    for col in sorted(set(profile.nulls) | set(stats['null_counts_after'])):
        lines.append(f"| {col} | {profile.nulls.get(col, 'Not in source')} | {stats['null_counts_after'].get(col, 0):,} |")
    lines += ['', '## Profiling', '', 'All source columns are ingested as text to protect identifiers and ZIP codes. '
              'Sample-inferred dtypes, file row counts, and categorical cardinalities are in `profile.json`. '
              'Cardinalities count trimmed nonempty source labels, capped at 100,000 with explicit lower-bound indicators.',
              '', '## Transformations and duplicate policy', '',
              '- Snake-case headers; fail on header collisions and missing required ID/date columns. Preserve additional source fields.',
              '- Trim non-narrative fields. Empty strings and explicit NULL/null/NaN/nan/N/A tokens become null. Literal NA is retained.',
              '- Narratives retain original text; only entirely blank narratives become null. No company/product/issue case merging.',
              '- State codes uppercase; recognized Yes/No-like values normalize. Unknown responses retain their source values and receive a flag.',
              '- Dates accept ISO YYYY-MM-DD and US MM/DD/YYYY. Unparseable values become null, with original text and quality flags retained.',
              '- Negative dispatch intervals and missing IDs remain in the dataset and are flagged. Null IDs use record_key for technical identity.',
              '- Exact source-field duplicates use SHA-256 length-prefixed fingerprints (cryptographic collision risk is negligible).',
              '- Remaining duplicate normalized IDs retain the first record by sorted file path and row order. No unsupported latest-version inference.',
              '- Excluded rows, including conflicting versions, are preserved in `data/processed/duplicates_audit.csv` with source location and reason.',
              '- Timeliness rates use only known official Yes/No responses. Dispatch days do not imply resolution time or an invented SLA.',
              '- Unavailable narrative/other optional source fields generate null indicators, not fabricated zero values.',
              '', '## Validation results', '', '```json', json.dumps({k:v for k,v in validation.items() if k!='view_samples'}, indent=2), '```',
              '', f'Source file size and modification timestamps unchanged: **{snapshots}**.',
              f'Completed in {elapsed:.1f} seconds. View samples and query execution counts are in `profile.json`.']
    (REPORTS / 'data_quality_report.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')

def run(args):
    prepare_dirs()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s',
                        handlers=[logging.FileHandler(ROOT / 'logs/pipeline.log', encoding='utf-8'), logging.StreamHandler()])
    started = time.monotonic()
    logging.info('Pipeline start')
    folder, files, inventory = discover_sources(args.raw_dir)
    before = {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in files}
    logging.info('Raw sources detected: %s', [str(p) for p in files])
    # Work files never overlap the raw input tree; a successful run publishes them.
    for out in [PROCESSED, DATABASE.parent, REPORTS, ROOT / 'logs']:
        if out.resolve().is_relative_to(folder.resolve()):
            raise ValueError('Output directory overlaps immutable raw source')
    work_db = DATABASE.with_name('complaints_mis.building.db')
    state_db = DATABASE.with_name('dedup_state.building.db')
    for path in [work_db, state_db]:
        for suffix in ['', '-wal', '-shm']:
            Path(str(path)+suffix).unlink(missing_ok=True)
    con = connect(work_db)
    con.execute('ATTACH DATABASE ? AS tracking', (str(state_db),))
    con.execute('CREATE TABLE tracking.seen (hash TEXT PRIMARY KEY) WITHOUT ROWID')
    con.execute('CREATE TABLE tracking.ids (id TEXT PRIMARY KEY) WITHOUT ROWID')
    profile = RawProfile()
    stats = Counter(input_rows=0, output_rows=0, exact_duplicates_removed=0,
                    duplicate_id_records_removed=0, raw_duplicate_id_rows=0, flagged_rows=0)
    null_after, flags = Counter(), Counter()
    csv_path = PROCESSED / 'complaints_clean.building.csv'
    audit_path = PROCESSED / 'duplicates_audit.building.csv'
    csv_path.unlink(missing_ok=True)
    audit_path.unlink(missing_ok=True)
    headers = {}
    all_columns = []
    for path in files:
        head = pd.read_csv(path, nrows=0, encoding=args.encoding)
        normalized = [snake(c) for c in head.columns]
        if len(normalized)!=len(set(normalized)) or any(not c for c in normalized):
            raise ValueError(f'Invalid/colliding normalized headers in {path}')
        if not {'complaint_id', 'date_received'}.issubset(normalized):
            raise ValueError(f'{path} lacks required complaint_id/date_received: {normalized}')
        headers[path] = normalized
        all_columns.extend(c for c in normalized if c not in all_columns)
        profile.sample_dtypes[str(path.relative_to(folder))] = {snake(k):str(v) for k,v in pd.read_csv(path,nrows=1000,encoding=args.encoding).dtypes.items()}
    output_columns = None
    try:
        for path in files:
            file_name = str(path.relative_to(folder))
            offset = 0
            for raw in pd.read_csv(path, chunksize=args.chunksize, dtype='string', keep_default_na=False,
                                   na_filter=False, encoding=args.encoding, on_bad_lines='error', skip_blank_lines=False):
                raw.columns = headers[path]
                raw = raw.reset_index(drop=True)
                available = set(raw.columns)
                profile.add(raw, file_name)
                hashes = fingerprints(raw)
                ids = raw['complaint_id'].str.strip().replace(['', 'NULL', 'null', 'NaN', 'nan', 'N/A'], pd.NA)
                pd.DataFrame({'hash': hashes, 'id': ids}).to_sql('chunk_keys', con, if_exists='replace', index=False)
                known = {r[0] for r in con.execute('SELECT k.hash FROM chunk_keys k JOIN tracking.seen s ON s.hash=k.hash')}
                exact = hashes.isin(known) | hashes.duplicated()
                with con:
                    con.execute('INSERT OR IGNORE INTO tracking.seen SELECT hash FROM chunk_keys')
                    changed = con.total_changes
                    con.execute('INSERT OR IGNORE INTO tracking.ids SELECT id FROM chunk_keys WHERE id IS NOT NULL')
                    new_ids = con.total_changes - changed
                stats['raw_duplicate_id_rows'] += int(ids.notna().sum()) - new_ids
                if output_columns is None:
                    template = transform_data(raw.iloc[:0], available)
                    # All source columns across files have a stable CSV position.
                    output_columns = list(template.columns) + [c for c in all_columns if c not in template] + ['source_file', 'source_row']
                    initialize(con, output_columns)
                known_ids = {r[0] for r in con.execute('SELECT k.id FROM chunk_keys k JOIN complaints_clean c ON c.complaint_id=k.id WHERE k.id IS NOT NULL')}
                candidates = ids[~exact]
                conflict = pd.Series(False, index=raw.index)
                conflict.loc[candidates.index] = candidates.notna() & (candidates.isin(known_ids) | candidates.duplicated())
                excluded = exact | conflict
                if excluded.any():
                    audit = raw.loc[excluded].reindex(columns=all_columns).copy()
                    audit['source_file'] = file_name
                    audit['source_row'] = audit.index + offset + 1
                    audit['exclusion_reason'] = exact.loc[audit.index].map({True:'exact_duplicate', False:'duplicate_complaint_id'})
                    audit.to_csv(audit_path, mode='a', index=False, header=not audit_path.exists())
                clean = transform_data(raw.loc[~excluded], available)
                clean['source_file'] = file_name
                clean['source_row'] = pd.Series(clean.index + offset + 1, index=clean.index, dtype='Int64')
                clean = clean.reindex(columns=output_columns)
                validate_chunk(clean)
                clean.to_csv(csv_path, mode='a', index=False, header=not csv_path.exists())
                insert_frame(con, clean)
                null_after.update({c:int(n) for c,n in clean.isna().sum().items()})
                quality = [c for c in clean if c.startswith('invalid_') or c in ['missing_complaint_id','negative_days_to_send','unknown_timely_response']]
                flags.update({c:int(clean[c].sum()) for c in quality})
                stats['flagged_rows'] += int(clean[quality].any(axis=1).sum())
                stats['input_rows'] += len(raw)
                stats['output_rows'] += len(clean)
                stats['exact_duplicates_removed'] += int(exact.sum())
                stats['duplicate_id_records_removed'] += int(conflict.sum())
                offset += len(raw)
                logging.info('Chunk complete: input=%s retained=%s duplicates=%s flagged=%s SQLite loaded=%s',
                             stats['input_rows'],stats['output_rows'],stats['exact_duplicates_removed']+stats['duplicate_id_records_removed'],stats['flagged_rows'],len(clean))
        if not stats['input_rows']:
            raise ValueError('Dataset contains no records')
        if not audit_path.exists():
            pd.DataFrame(columns=all_columns+['source_file','source_row','exclusion_reason']).to_csv(audit_path,index=False)
        logging.info('Raw ingestion complete; building dimensions, fact table, indexes and views')
        con.execute('DROP TABLE chunk_keys')
        con.commit()
        con.execute('DETACH DATABASE tracking')
        build_model(con)
        logging.info('Analytical model complete; validating full counts, keys, views and all analysis queries')
        validation = validate_database(con, stats)
        stats['null_counts_after'] = dict(null_after)
        stats['quality_flags'] = dict(flags)
        unchanged = all((p.stat().st_size,p.stat().st_mtime_ns)==before[str(p)] for p in files)
        if not unchanged:
            raise ValueError('Source file metadata changed during pipeline')
        # Small aggregated exports offer a driver-free Power BI entry point.
        for view in validation['view_samples']:
            pd.read_sql_query(f'SELECT * FROM {view}', con).to_csv(PROCESSED / f'{view}.csv', index=False)
        con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        con.close()
        work_db.replace(DATABASE)
        csv_path.replace(PROCESSED / 'complaints_clean.csv')
        audit_path.replace(PROCESSED / 'duplicates_audit.csv')
        for suffix in ['', '-wal', '-shm']:
            Path(str(state_db)+suffix).unlink(missing_ok=True)
        write_report(profile, stats, validation, inventory, unchanged, time.monotonic()-started)
        logging.info('Pipeline complete: %s', dict(stats))
    except Exception:
        con.close()
        logging.exception('Pipeline failed; existing published database/clean CSV retained. Building files are incomplete.')
        raise

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', help='Raw directory; auto-detect complaint/ then complaints.csv/')
    parser.add_argument('--chunksize', type=int, default=CHUNK_SIZE)
    parser.add_argument('--encoding', default='utf-8-sig')
    arguments = parser.parse_args()
    if arguments.chunksize<=0:
        parser.error('--chunksize must be positive')
    run(arguments)
