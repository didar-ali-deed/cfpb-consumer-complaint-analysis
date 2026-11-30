"""Train and use a time-aware baseline model for CFPB timeliness labels.

Train with:   python -m src.timeliness_ml train
Score with:   python -m src.timeliness_ml predict --input data/processed/complaints_clean.csv
"""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score,
                             classification_report, confusion_matrix,
                             precision_recall_fscore_support, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .config import ROOT, PROCESSED, REPORTS

TARGET = 'not_timely_response'
DATE = 'date_received'
CATEGORICAL_FEATURES = [
    'product', 'sub_product', 'issue', 'sub_issue',
    'company', 'state', 'submitted_via',
]
NUMERIC_FEATURES = ['received_year', 'received_month_num']
FEATURE_COLUMNS = [DATE, *CATEGORICAL_FEATURES]
TRAIN_COLUMNS = [*FEATURE_COLUMNS, 'timely_response']
PREDICT_COLUMNS = ['complaint_id', *FEATURE_COLUMNS]
MODEL_PATH = ROOT / 'models' / 'not_timely_response.joblib'
METRICS_PATH = REPORTS / 'timeliness_model_metrics.json'
PREDICTIONS_PATH = PROCESSED / 'timeliness_predictions.csv'


def make_features(frame):
    """Build only fields available when a complaint is received."""
    dates = pd.to_datetime(frame[DATE], errors='coerce')
    features = frame.reindex(columns=CATEGORICAL_FEATURES).copy()
    for column in CATEGORICAL_FEATURES:
        features[column] = features[column].fillna('').astype('string').str.strip()
        features[column] = features[column].mask(features[column].eq(''), '__MISSING__')
    features['received_year'] = dates.dt.year.astype('float64')
    features['received_month_num'] = dates.dt.month.astype('float64')
    return features


def _sample_from_csv(path, sample_size, chunksize, seed):
    """Read in chunks and maintain a uniform reservoir of labeled rows."""
    if not path.is_file():
        raise FileNotFoundError(
            f'Cleaned data not found: {path}. Run `python run_pipeline.py` first.'
        )
    rng = np.random.default_rng(seed)
    reservoir = pd.DataFrame()
    eligible_seen = 0
    for chunk in pd.read_csv(
        path, usecols=TRAIN_COLUMNS, chunksize=chunksize, dtype='string',
        keep_default_na=False, na_filter=False, encoding='utf-8-sig',
    ):
        labels = chunk['timely_response'].str.strip().str.lower()
        dates = pd.to_datetime(chunk[DATE], errors='coerce')
        valid = labels.isin(['yes', 'no']) & dates.notna()
        if not valid.any():
            continue
        batch = chunk.loc[valid, FEATURE_COLUMNS].copy()
        batch[DATE] = dates.loc[valid]
        batch[TARGET] = labels.loc[valid].eq('no').astype('int8')
        batch = pd.concat([make_features(batch), batch[[DATE, TARGET]]], axis=1)
        batch = batch.loc[:, [DATE, *CATEGORICAL_FEATURES, *NUMERIC_FEATURES, TARGET]]
        batch_size = len(batch)
        total = eligible_seen + batch_size
        if total <= sample_size:
            reservoir = pd.concat([reservoir, batch], ignore_index=True)
        else:
            # Choose the new/old row counts with a hypergeometric draw, then
            # sample each group uniformly to keep a bounded, reproducible sample.
            new_kept = int(rng.hypergeometric(batch_size, eligible_seen, sample_size))
            old_kept = sample_size - new_kept
            if old_kept:
                reservoir = reservoir.sample(
                    n=old_kept, random_state=int(rng.integers(0, 2**32 - 1))
                )
            else:
                reservoir = reservoir.iloc[:0]
            if new_kept:
                batch = batch.sample(
                    n=new_kept, random_state=int(rng.integers(0, 2**32 - 1))
                )
            else:
                batch = batch.iloc[:0]
            reservoir = pd.concat([reservoir, batch], ignore_index=True)
        eligible_seen = total
    if reservoir.empty:
        raise ValueError('No rows with a valid Yes/No timely response and received date were found.')
    return reservoir, eligible_seen


def _build_model(min_category_frequency, seed):
    categorical = OneHotEncoder(
        handle_unknown='ignore', min_frequency=min_category_frequency,
        sparse_output=True,
    )
    numeric = Pipeline([
        ('impute', SimpleImputer(strategy='median')),
        ('scale', StandardScaler()),
    ])
    preprocessing = ColumnTransformer([
        ('categorical', categorical, CATEGORICAL_FEATURES),
        ('numeric', numeric, NUMERIC_FEATURES),
    ])
    classifier = LogisticRegression(
        solver='saga', class_weight='balanced', max_iter=300,
        tol=1e-3, random_state=seed,
    )
    return Pipeline([('preprocessing', preprocessing), ('classifier', classifier)])


def train(args):
    source = Path(args.input).resolve()
    rows, eligible_seen = _sample_from_csv(source, args.sample_size, args.chunksize, args.seed)
    dates = rows[DATE]
    # The supplied starter sample is sorted irregularly and has a large date
    # concentration. A median-date boundary gives the test period enough rows
    # while keeping a strictly forward-in-time evaluation.
    cutoff = dates.quantile(0.5)
    train_mask = dates < cutoff
    test_mask = ~train_mask
    train_rows, test_rows = rows.loc[train_mask], rows.loc[test_mask]
    y_train = train_rows[TARGET].astype('int8')
    y_test = test_rows[TARGET].astype('int8')
    if y_train.nunique() < 2 or y_test.nunique() < 2:
        raise ValueError(
            'The sampled time split does not contain both target classes in train and test. '
            'Try a larger --sample-size.'
        )
    x_train = train_rows[CATEGORICAL_FEATURES + NUMERIC_FEATURES]
    x_test = test_rows[CATEGORICAL_FEATURES + NUMERIC_FEATURES]
    model = _build_model(args.min_category_frequency, args.seed)
    model.fit(x_train, y_train)
    scores = model.predict_proba(x_test)[:, list(model.classes_).index(1)]
    predictions = (scores >= 0.5).astype('int8')
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_test, predictions, labels=[1], zero_division=0,
    )
    matrix = confusion_matrix(y_test, predictions, labels=[0, 1])
    classifier = model.named_steps['classifier']
    encoder = model.named_steps['preprocessing'].named_transformers_['categorical']
    feature_names = list(encoder.get_feature_names_out(CATEGORICAL_FEATURES)) + NUMERIC_FEATURES
    coefficients = classifier.coef_[0]
    top_risk = sorted(zip(feature_names, coefficients), key=lambda item: item[1], reverse=True)[:20]
    top_lower_risk = sorted(zip(feature_names, coefficients), key=lambda item: item[1])[:20]
    metrics = {
        'model': 'class-weighted logistic regression',
        'target': 'not_timely_response (1 = source label No; 0 = Yes)',
        'positive_class': 'No, source-reported not-timely response',
        'input_file': str(source),
        'eligible_rows_seen': eligible_seen,
        'sample_rows': len(rows),
        'train_rows': len(train_rows),
        'test_rows': len(test_rows),
        'split_strategy': 'Temporal holdout: received dates on/after the sample median date',
        'test_start_date': cutoff.strftime('%Y-%m-%d'),
        'train_date_range': [dates.loc[train_mask].min().strftime('%Y-%m-%d'),
                             dates.loc[train_mask].max().strftime('%Y-%m-%d')],
        'test_date_range': [dates.loc[test_mask].min().strftime('%Y-%m-%d'),
                            dates.loc[test_mask].max().strftime('%Y-%m-%d')],
        'test_not_timely_rate': float(y_test.mean()),
        'test_metrics_at_score_threshold_0_5': {
            'accuracy': float(accuracy_score(y_test, predictions)),
            'precision_not_timely': float(precision[0]),
            'recall_not_timely': float(recall[0]),
            'f1_not_timely': float(f1[0]),
            'roc_auc': float(roc_auc_score(y_test, scores)),
            'average_precision': float(average_precision_score(y_test, scores)),
            'confusion_matrix_labels_0_yes_1_no': matrix.tolist(),
            'classification_report': classification_report(
                y_test, predictions, labels=[0, 1],
                target_names=['timely_yes', 'not_timely_no'],
                output_dict=True, zero_division=0,
            ),
        },
        'top_associated_with_not_timely': [
            {'feature': name, 'coefficient': float(value)} for name, value in top_risk
        ],
        'top_associated_with_timely': [
            {'feature': name, 'coefficient': float(value)} for name, value in top_lower_risk
        ],
        'features': CATEGORICAL_FEATURES + NUMERIC_FEATURES,
        'excluded_outcome_or_post_outcome_fields': [
            'date_sent_to_company', 'days_to_send_company', 'company_response_to_consumer',
            'company_public_response', 'timely_response', 'is_timely_response',
            'complaint_id', 'zip_code',
        ],
        'seed': args.seed,
        'score_note': 'Scores come from a class-weighted model and are not calibrated probabilities or causal effects.',
    }
    artifact = {
        'pipeline': model,
        'features': CATEGORICAL_FEATURES + NUMERIC_FEATURES,
        'positive_class': 'source label No (not timely)',
        'threshold': 0.5,
        'score_note': metrics['score_note'],
    }
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding='utf-8')
    print(json.dumps({
        'model_file': str(MODEL_PATH),
        'metrics_file': str(METRICS_PATH),
        'eligible_rows_seen': eligible_seen,
        'sample_rows': len(rows),
        'test_start_date': metrics['test_start_date'],
        'test_metrics_at_score_threshold_0_5': metrics['test_metrics_at_score_threshold_0_5'],
    }, indent=2))


def predict(args):
    model_file = Path(args.model).resolve()
    source = Path(args.input).resolve()
    destination = Path(args.output).resolve()
    if not model_file.is_file():
        raise FileNotFoundError(f'Model not found: {model_file}. Train it first.')
    if not source.is_file():
        raise FileNotFoundError(f'Input CSV not found: {source}')
    artifact = joblib.load(model_file)
    model = artifact['pipeline']
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.unlink(missing_ok=True)
    first = True
    positive_index = list(model.classes_).index(1)
    for chunk in pd.read_csv(
        source, usecols=PREDICT_COLUMNS, chunksize=args.chunksize, dtype='string',
        keep_default_na=False, na_filter=False, encoding='utf-8-sig',
    ):
        features = make_features(chunk)
        x = features[CATEGORICAL_FEATURES + NUMERIC_FEATURES]
        scores = model.predict_proba(x)[:, positive_index]
        result = pd.DataFrame({
            'complaint_id': chunk['complaint_id'],
            DATE: chunk[DATE],
            'not_timely_score': scores,
            'predicted_not_timely_at_0_5': (scores >= 0.5).astype('int8'),
        })
        result.to_csv(destination, mode='w' if first else 'a', index=False, header=first)
        first = False
    print(f'Saved row-level scores to {destination}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    train_parser = commands.add_parser('train', help='Train and evaluate on a temporal holdout')
    train_parser.add_argument('--input', default=str(PROCESSED / 'complaints_clean.csv'))
    train_parser.add_argument('--sample-size', type=int, default=250_000)
    train_parser.add_argument('--chunksize', type=int, default=100_000)
    train_parser.add_argument('--min-category-frequency', type=int, default=25)
    train_parser.add_argument('--seed', type=int, default=42)
    predict_parser = commands.add_parser('predict', help='Score rows with a trained model')
    predict_parser.add_argument('--input', default=str(PROCESSED / 'complaints_clean.csv'))
    predict_parser.add_argument('--output', default=str(PREDICTIONS_PATH))
    predict_parser.add_argument('--model', default=str(MODEL_PATH))
    predict_parser.add_argument('--chunksize', type=int, default=100_000)
    args = parser.parse_args()
    if args.command == 'train':
        if args.sample_size < 100 or args.chunksize <= 0 or args.min_category_frequency <= 0:
            parser.error('sample-size must be at least 100; chunksize and min-category-frequency must be positive')
        train(args)
    else:
        if args.chunksize <= 0:
            parser.error('chunksize must be positive')
        predict(args)


if __name__ == '__main__':
    main()
