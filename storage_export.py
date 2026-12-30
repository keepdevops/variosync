"""
Helpers for combining/exporting stored records (used by the dashboard Storage card).
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from logger import get_logger

logger = get_logger()

DEFAULT_EXPORT_ALL_FILE_LIMIT = 5000


def resolve_export_all_file_limit(
    config: Optional[Dict[str, Any]] = None,
    default: int = DEFAULT_EXPORT_ALL_FILE_LIMIT,
) -> int:
    """
    Resolve the Export-all storage-file safety cap.

    Precedence:
      1. env ``VARIOSYNC_EXPORT_ALL_LIMIT``
      2. ``Data.export_all_file_limit`` in config
      3. ``default`` (5000)
    """
    env_val = os.getenv("VARIOSYNC_EXPORT_ALL_LIMIT")
    if env_val is not None and str(env_val).strip() != "":
        try:
            return max(1, int(env_val))
        except ValueError:
            logger.warning(f"Invalid VARIOSYNC_EXPORT_ALL_LIMIT={env_val!r}; using config/default")

    if config:
        data = config.get("Data") if isinstance(config.get("Data"), dict) else {}
        # Also accept flat get via Config-like objects passed as dict already
        raw = None
        if isinstance(config, dict):
            raw = (config.get("Data") or {}).get("export_all_file_limit")
            if raw is None:
                raw = config.get("export_all_file_limit")
        if raw is not None:
            try:
                return max(1, int(raw))
            except (TypeError, ValueError):
                logger.warning(f"Invalid Data.export_all_file_limit={raw!r}; using default {default}")

    return max(1, int(default))


def load_records_from_storage_key(storage, file_key: str) -> List[Dict[str, Any]]:
    """Load one storage object into a list of records via FileLoader."""
    from file_loader import FileLoader

    file_data = storage.load(file_key)
    if not file_data:
        return []
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=Path(file_key).suffix)
    temp_file.write(file_data)
    temp_file.close()
    try:
        return FileLoader().load(temp_file.name) or []
    finally:
        try:
            os.unlink(temp_file.name)
        except OSError:
            pass


def load_all_stored_records(
    storage,
    limit: Optional[int] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Combine records from stored files.

    Returns ``(records, meta)`` where meta includes total_keys, scanned,
    truncated, and limit.
    """
    combined: List[Dict[str, Any]] = []
    all_keys = list(storage.list_keys())
    total_keys = len(all_keys)
    soft_limit = resolve_export_all_file_limit(config=config) if limit is None else max(1, int(limit))
    keys = all_keys[:soft_limit]
    truncated = total_keys > len(keys)

    for key in keys:
        try:
            if key.lower().endswith(".json"):
                raw = storage.load(key)
                if not raw:
                    continue
                payload = json.loads(raw.decode("utf-8"))
                if isinstance(payload, list):
                    combined.extend(payload)
                elif isinstance(payload, dict):
                    combined.append(payload)
            else:
                combined.extend(load_records_from_storage_key(storage, key))
        except Exception as e:
            logger.warning(f"Skipping storage key {key}: {e}")

    meta = {
        "total_keys": total_keys,
        "scanned": len(keys),
        "truncated": truncated,
        "limit": soft_limit,
    }
    return combined, meta
