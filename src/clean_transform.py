"""Compatibility exports for code using the original combined ETL module."""
from .transforming import transform_data


def transform(raw, available):
    """Clean raw values and engineer MIS fields."""
    return transform_data(raw, available)
