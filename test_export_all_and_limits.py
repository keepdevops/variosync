#!/usr/bin/env python3
"""Tests for export-all file cap and memory_limit file-size enforcement."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestExportAllLimit(unittest.TestCase):
    def test_resolve_env_overrides_config(self):
        from storage_export import resolve_export_all_file_limit

        os.environ["VARIOSYNC_EXPORT_ALL_LIMIT"] = "7"
        try:
            self.assertEqual(
                resolve_export_all_file_limit(config={"Data": {"export_all_file_limit": 99}}),
                7,
            )
        finally:
            del os.environ["VARIOSYNC_EXPORT_ALL_LIMIT"]

    def test_resolve_config_value(self):
        from storage_export import resolve_export_all_file_limit

        os.environ.pop("VARIOSYNC_EXPORT_ALL_LIMIT", None)
        self.assertEqual(
            resolve_export_all_file_limit(config={"Data": {"export_all_file_limit": 12}}),
            12,
        )

    def test_load_all_truncates_and_sets_meta(self):
        from storage_export import load_all_stored_records

        storage = MagicMock()
        # 5 keys, limit 2 → truncated
        storage.list_keys.return_value = [f"k{i}.json" for i in range(5)]

        def _load(key):
            payload = [{"series_id": key, "timestamp": "2024-01-01T00:00:00", "measurements": {"v": 1}}]
            return json.dumps(payload).encode("utf-8")

        storage.load.side_effect = _load
        records, meta = load_all_stored_records(storage, limit=2)
        self.assertTrue(meta["truncated"])
        self.assertEqual(meta["limit"], 2)
        self.assertEqual(meta["scanned"], 2)
        self.assertEqual(meta["total_keys"], 5)
        self.assertEqual(len(records), 2)


class TestMemoryLimitEnforcement(unittest.TestCase):
    def test_process_rejects_oversized_file(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "config.json"
            data_dir = Path(td) / "data"
            data_dir.mkdir()
            cfg_path.write_text(
                json.dumps(
                    {
                        "Data": {"storage_backend": "local", "csv_dir": str(data_dir)},
                        "Logging": {"level": "WARNING", "file": str(Path(td) / "t.log")},
                        "Authentication": {
                            "development_mode": True,
                            "enforce_payment": False,
                            "require_license_validation": False,
                        },
                        "Performance": {"memory_limit": 1},  # 1 MB cap
                    }
                )
            )
            sample = Path(td) / "big.json"
            # Just over 1 MiB of padding inside a JSON string payload
            sample.write_text('{"series_id":"X","timestamp":"2024-01-01T00:00:00","measurements":{"v":1},"pad":"' + ("x" * (1024 * 1024)) + '"}')
            self.assertGreater(sample.stat().st_size, 1024 * 1024)
            from main import VariosyncApp

            app = VariosyncApp(str(cfg_path))
            self.assertFalse(app.process_data_file(str(sample), "time_series"))

    def test_process_accepts_under_limit(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "config.json"
            data_dir = Path(td) / "data"
            data_dir.mkdir()
            cfg_path.write_text(
                json.dumps(
                    {
                        "Data": {"storage_backend": "local", "csv_dir": str(data_dir)},
                        "Logging": {"level": "WARNING", "file": str(Path(td) / "t.log")},
                        "Authentication": {
                            "development_mode": True,
                            "enforce_payment": False,
                            "require_license_validation": False,
                        },
                        "Performance": {"memory_limit": 10},
                    }
                )
            )
            sample = Path(td) / "sample.json"
            sample.write_text(
                json.dumps(
                    [
                        {
                            "series_id": "X",
                            "timestamp": "2024-01-01T00:00:00",
                            "measurements": {"v": 1},
                        }
                    ]
                )
            )
            from main import VariosyncApp

            app = VariosyncApp(str(cfg_path))
            self.assertTrue(app.process_data_file(str(sample), "time_series"))


class TestStooqDetect(unittest.TestCase):
    def test_detect_stooq_from_content(self):
        from file_loader import FileLoader

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "prices.txt"
            path.write_text(
                "TICKER,PER,DATE,TIME,OPEN,HIGH,LOW,CLOSE,VOL,OPENINT\n"
                "AAPL.US,D,20240115,000000,1,2,0.5,1.5,100,0\n"
            )
            self.assertEqual(FileLoader.detect_format(str(path)), "stooq")

    def test_plain_txt_stays_txt(self):
        from file_loader import FileLoader

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "series.txt"
            path.write_text("series_id\ttimestamp\tvalue\nA\t2024-01-01T00:00:00\t1\n")
            self.assertEqual(FileLoader.detect_format(str(path)), "txt")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
