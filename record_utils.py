"""
Shared helpers for normalizing records and preparing tabular exports.
"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, Iterable, List, Optional

# Fields that stay at the top level of a nested VarioSync record.
RESERVED_KEYS = {
    "series_id",
    "ticker",
    "timestamp",
    "date",
    "format",
    "metadata",
    "measurements",
}


def is_missing(value: Any) -> bool:
    """Return True for None / NaN / empty-string values."""
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    try:
        # pandas / numpy NA scalars
        if value != value:  # noqa: PLR0124
            return True
    except Exception:
        pass
    if isinstance(value, str) and value.strip() == "":
        return True
    return False


def coerce_measurement_value(value: Any) -> Any:
    """Coerce a measurement to int/float/str when possible."""
    if is_missing(value):
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return None
        try:
            if "." not in text and "e" not in text.lower():
                return int(text)
            return float(text)
        except ValueError:
            return text
    return value


def is_valid_measurement(value: Any) -> bool:
    """True when value can live in a measurements dict."""
    if is_missing(value):
        return False
    if isinstance(value, (int, float, str, bool)):
        return True
    return False


def serialize_nested(value: Any) -> Any:
    """JSON-encode dict/list values for tabular backends; leave scalars alone."""
    if is_missing(value):
        return None
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, default=str)
    return value


def normalize_to_nested_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert a flat tabular row (or already-nested record) into the nested
    VarioSync shape: series_id, timestamp, measurements{...}, optional metadata/format.

    Preserves existing nested JSON records. Maps measurement_* columns and other
    non-reserved fields into measurements. Drops empty/NaN measurement values.
    """
    if not isinstance(record, dict):
        raise TypeError("Record must be a dictionary")

    out: Dict[str, Any] = dict(record)

    if "series_id" not in out and out.get("ticker"):
        out["series_id"] = str(out["ticker"])
    if "timestamp" not in out and out.get("date") is not None:
        out["timestamp"] = str(out["date"])

    measurements: Dict[str, Any] = {}
    existing = out.get("measurements")
    if isinstance(existing, dict):
        for key, value in existing.items():
            coerced = coerce_measurement_value(value)
            if is_valid_measurement(coerced):
                measurements[str(key)] = coerced
    elif existing is not None and not is_missing(existing):
        # Unexpected non-dict measurements — stash as a single value.
        coerced = coerce_measurement_value(existing)
        if is_valid_measurement(coerced):
            measurements["value"] = coerced

    for key, value in list(out.items()):
        if key in RESERVED_KEYS:
            continue
        if key.startswith("measurement_"):
            mkey = key[len("measurement_") :]
            coerced = coerce_measurement_value(value)
            if is_valid_measurement(coerced):
                measurements[mkey] = coerced
            continue
        coerced = coerce_measurement_value(value)
        if is_valid_measurement(coerced):
            measurements[str(key)] = coerced

    # Rebuild top-level reserved fields only.
    nested: Dict[str, Any] = {
        "series_id": str(out.get("series_id") or out.get("ticker") or "UNKNOWN"),
        "timestamp": out.get("timestamp", ""),
        "measurements": measurements,
    }
    if "format" in out and out["format"] is not None:
        nested["format"] = out["format"]
    if "metadata" in out and out["metadata"] is not None and not is_missing(out["metadata"]):
        meta = out["metadata"]
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except json.JSONDecodeError:
                pass
        nested["metadata"] = meta
    if "ticker" in out and out["ticker"] is not None:
        nested.setdefault("format", nested.get("format"))
        # Keep ticker only as alias inside metadata if useful; series_id is canonical.
        if not isinstance(nested.get("metadata"), dict):
            nested["metadata"] = nested.get("metadata") or {}
        if isinstance(nested["metadata"], dict):
            nested["metadata"].setdefault("ticker", str(out["ticker"]))

    if isinstance(nested.get("timestamp"), (int, float)):
        nested["timestamp"] = str(nested["timestamp"])
    elif nested.get("timestamp") is not None:
        nested["timestamp"] = str(nested["timestamp"])

    return nested


def flatten_records_for_tabular(data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Flatten nested records for DataFrame-oriented exporters.
    - Expands measurements into measurement_<key> columns
    - JSON-serializes nested metadata (and any leftover dict/list values)
    """
    flattened: List[Dict[str, Any]] = []
    for record in data:
        flat: Dict[str, Any] = {}
        for key, value in record.items():
            if key == "measurements" and isinstance(value, dict):
                for m_key, m_value in value.items():
                    flat[f"measurement_{m_key}"] = coerce_measurement_value(m_value)
            else:
                flat[key] = serialize_nested(value)
        flattened.append(flat)
    return flattened


def records_to_dataframe(data: List[Dict[str, Any]]):
    """Build a pandas DataFrame from records with nested fields flattened."""
    import pandas as pd

    flat = flatten_records_for_tabular(data)
    df = pd.DataFrame(flat)
    # Replace remaining NaN with None for backends that dislike NaN in object cols
    return df.where(pd.notnull(df), None)
