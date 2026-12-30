#!/usr/bin/env python3
"""
Unit/integration tests for flat-row processing, Arrow round-trip,
nested-metadata exports, DuckDB empty-tempfile export, and CLI convert.

Nested records with a measurements object must pass through unchanged.
Offset timestamps convert to UTC. Optional Avro/HDF5/Zarr tests skip when
their packages are missing (pytest.importorskip).
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

import pytest

# Ensure repo root on path
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


SAMPLE_NESTED = [
    {
        "series_id": "AAPL",
        "timestamp": "2024-01-15T09:30:00",
        "measurements": {"open": 150.25, "high": 152.30, "low": 149.80, "close": 151.50, "volume": 1000000},
        "metadata": {"exchange": "NASDAQ", "tags": ["equity", "tech"]},
        "extra_top_level": "keep-me",
    },
    {
        "series_id": "AAPL",
        "timestamp": "2024-01-15T10:00:00",
        "measurements": {"open": 151.50, "high": 153.20, "low": 151.00, "close": 152.75, "volume": 1200000},
        "metadata": {"exchange": "NASDAQ", "tags": ["equity", "tech"]},
    },
]

FLAT_ROWS = [
    {
        "series_id": "MSFT",
        "timestamp": "2024-01-15T09:30:00",
        "open": 380.5,
        "high": 382.0,
        "low": 379.25,
        "close": 381.0,
        "volume": 500000,
    },
    {
        "series_id": "MSFT",
        "timestamp": "2024-01-15T10:00:00",
        "open": 381.0,
        "high": "",
        "low": None,
        "close": 382.5,
        "volume": 510000,
    },
]


class TestNormalizeAndProcess(unittest.TestCase):
    def test_normalize_flat_row(self):
        from record_utils import normalize_to_nested_record

        nested = normalize_to_nested_record(FLAT_ROWS[0])
        self.assertEqual(nested["series_id"], "MSFT")
        self.assertIn("open", nested["measurements"])
        self.assertEqual(nested["measurements"]["close"], 381.0)

    def test_normalize_preserves_nested_unchanged(self):
        """Nested measurements records must not be coerced or rebuilt."""
        from record_utils import normalize_to_nested_record

        original = {
            "series_id": "AAPL",
            "timestamp": "2024-01-15T09:30:00",
            "measurements": {"code": "001", "open": 150.25},
            "metadata": {"exchange": "NASDAQ"},
            "source": "keep-me",
            "format": "yahoo",
        }
        out = normalize_to_nested_record(original)
        self.assertIs(out, original)
        self.assertEqual(out["measurements"]["code"], "001")  # no int coercion
        self.assertEqual(out["source"], "keep-me")  # not moved/dropped

    def test_normalize_drops_empty_cells(self):
        from record_utils import normalize_to_nested_record

        nested = normalize_to_nested_record(FLAT_ROWS[1])
        self.assertNotIn("high", nested["measurements"])
        self.assertNotIn("low", nested["measurements"])
        self.assertEqual(nested["measurements"]["close"], 382.5)

    def test_missing_series_id_not_unknown(self):
        """Flat rows without series_id/ticker must not invent UNKNOWN."""
        from record_utils import normalize_to_nested_record
        from data_processor import TimeSeriesProcessor

        flat = {"timestamp": "2024-01-15T09:30:00", "open": 1.0}
        nested = normalize_to_nested_record(flat)
        self.assertNotIn("series_id", nested)
        self.assertNotEqual(nested.get("series_id"), "UNKNOWN")

        proc = TimeSeriesProcessor()
        self.assertIsNone(proc.process_record(flat, "time_series"))

        # Nested missing series_id still fails validation (previous behavior)
        nested_missing = {
            "timestamp": "2024-01-15T09:30:00",
            "measurements": {"v": 1},
        }
        self.assertIs(normalize_to_nested_record(nested_missing), nested_missing)
        self.assertIsNone(proc.process_record(nested_missing, "time_series"))

    def test_processor_accepts_flat_rows(self):
        from data_processor import TimeSeriesProcessor

        proc = TimeSeriesProcessor()
        out = proc.process_record(FLAT_ROWS[0], "time_series")
        self.assertIsNotNone(out)
        self.assertIn("measurements", out)
        self.assertEqual(out["measurements"]["open"], 380.5)

    def test_processor_accepts_nested(self):
        from data_processor import TimeSeriesProcessor

        proc = TimeSeriesProcessor()
        # Use a clean nested record without extra_top_level (validation only cares about required fields)
        record = {
            "series_id": "AAPL",
            "timestamp": "2024-01-15T09:30:00",
            "measurements": {"open": 150.25, "close": 151.50},
            "metadata": {"exchange": "NASDAQ"},
        }
        out = proc.process_record(record, "time_series")
        self.assertIsNotNone(out)
        self.assertEqual(out["series_id"], "AAPL")
        self.assertEqual(out["measurements"]["open"], 150.25)


class TestUtcTimestamps(unittest.TestCase):
    def test_offset_converted_to_utc(self):
        from data_processor import TimeSeriesProcessor

        proc = TimeSeriesProcessor()
        # +05:00 → subtract 5 hours → 05:00:00 UTC
        self.assertEqual(
            proc.normalize_timestamp("2024-01-01T10:00:00+05:00"),
            "2024-01-01T05:00:00",
        )
        # Z → UTC
        self.assertEqual(
            proc.normalize_timestamp("2024-01-01T10:00:00Z"),
            "2024-01-01T10:00:00",
        )
        # Negative offset
        self.assertEqual(
            proc.normalize_timestamp("2024-01-01T10:00:00-04:00"),
            "2024-01-01T14:00:00",
        )

    def test_naive_timestamp_unchanged_shape(self):
        from data_processor import TimeSeriesProcessor

        proc = TimeSeriesProcessor()
        self.assertEqual(
            proc.normalize_timestamp("2024-01-01T10:00:00"),
            "2024-01-01T10:00:00",
        )

    def test_process_record_stores_utc(self):
        from data_processor import TimeSeriesProcessor

        proc = TimeSeriesProcessor()
        out = proc.process_record(
            {
                "series_id": "X",
                "timestamp": "2024-01-01T10:00:00+05:00",
                "measurements": {"v": 1},
            },
            "time_series",
        )
        self.assertIsNotNone(out)
        self.assertEqual(out["timestamp"], "2024-01-01T05:00:00")


class TestFlattenForExport(unittest.TestCase):
    def test_flatten_serializes_metadata(self):
        from record_utils import flatten_records_for_tabular

        flat = flatten_records_for_tabular(SAMPLE_NESTED)
        self.assertIsInstance(flat[0]["metadata"], str)
        meta = json.loads(flat[0]["metadata"])
        self.assertEqual(meta["exchange"], "NASDAQ")
        self.assertEqual(flat[0]["measurement_open"], 150.25)


class TestArrowRoundTrip(unittest.TestCase):
    def test_arrow_export_and_load(self):
        from file_exporter import FileExporter
        from file_loader import FileLoader

        data = [
            {
                "series_id": "AAPL",
                "timestamp": "2024-01-15T09:30:00",
                "measurements": {"open": 150.25, "close": 151.5},
                "metadata": {"exchange": "NASDAQ"},
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.arrow")
            self.assertTrue(FileExporter.export(data, path, "arrow"))
            records = FileLoader().load(path)
            self.assertIsNotNone(records)
            self.assertGreaterEqual(len(records), 1)
            from data_processor import TimeSeriesProcessor

            proc = TimeSeriesProcessor()
            processed = [proc.process_record(r, "time_series") for r in records]
            self.assertTrue(all(p is not None for p in processed))


class TestDuckDBEmptyTempfile(unittest.TestCase):
    def test_duckdb_export_on_empty_named_tempfile(self):
        from file_exporter import FileExporter

        data = [
            {
                "series_id": "AAPL",
                "timestamp": "2024-01-15T09:30:00",
                "measurements": {"open": 150.25},
                "metadata": {"exchange": "NASDAQ"},
            }
        ]
        with tempfile.NamedTemporaryFile(suffix=".duckdb", delete=False) as tmp:
            path = tmp.name
        try:
            self.assertTrue(FileExporter.export(data, path, "duckdb"))
            self.assertGreater(os.path.getsize(path), 0)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass


class TestNestedMetadataExports(unittest.TestCase):
    def test_sqlite_export(self):
        from file_exporter import FileExporter

        data = [
            {
                "series_id": "AAPL",
                "timestamp": "2024-01-15T09:30:00",
                "measurements": {"open": 150.25},
                "metadata": {"exchange": "NASDAQ", "tags": ["a"]},
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.sqlite")
            self.assertTrue(FileExporter.export(data, path, "sqlite"))
            conn = sqlite3.connect(path)
            rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            conn.close()
            self.assertTrue(rows)

    def test_hdf5_export(self):
        pytest.importorskip("tables")
        from file_exporter import FileExporter

        data = [
            {
                "series_id": "AAPL",
                "timestamp": "2024-01-15T09:30:00",
                "measurements": {"open": 150.25},
                "metadata": {"exchange": "NASDAQ", "tags": ["a"]},
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.h5")
            self.assertTrue(FileExporter.export(data, path, "h5"))

    def test_avro_export(self):
        pytest.importorskip("fastavro")
        from file_exporter import FileExporter

        data = [
            {
                "series_id": "AAPL",
                "timestamp": "2024-01-15T09:30:00",
                "measurements": {"open": 150.25},
                "metadata": {"exchange": "NASDAQ", "tags": ["a"]},
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.avro")
            self.assertTrue(FileExporter.export(data, path, "avro"))

    def test_zarr_export(self):
        pytest.importorskip("zarr")
        from file_exporter import FileExporter

        data = [
            {
                "series_id": "AAPL",
                "timestamp": "2024-01-15T09:30:00",
                "measurements": {"open": 150.25},
                "metadata": {"exchange": "NASDAQ"},
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.zarr")
            self.assertTrue(FileExporter.export(data, path, "zarr"))


class TestFlatTabularInputs(unittest.TestCase):
    def _roundtrip_process(self, fmt: str, suffix: str):
        from data_processor import TimeSeriesProcessor
        from file_exporter import FileExporter
        from file_loader import FileLoader

        data = [
            {
                "series_id": "AAPL",
                "timestamp": "2024-01-15T09:30:00",
                "measurements": {"open": 150.25, "close": 151.5},
                "metadata": {"exchange": "NASDAQ"},
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, f"flat{suffix}")
            self.assertTrue(FileExporter.export(data, path, fmt))
            records = FileLoader().load(path)
            self.assertIsNotNone(records)
            proc = TimeSeriesProcessor()
            outs = [proc.process_record(r, "time_series") for r in records]
            self.assertTrue(all(o is not None for o in outs), f"Failed processing after {fmt}")

    def test_parquet_flat(self):
        self._roundtrip_process("parquet", ".parquet")

    def test_feather_flat(self):
        self._roundtrip_process("feather", ".feather")

    def test_xlsx_flat(self):
        self._roundtrip_process("xlsx", ".xlsx")

    def test_csv_with_empty_cells(self):
        from data_processor import TimeSeriesProcessor
        from file_loader import FileLoader

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "empty.csv")
            with open(path, "w", encoding="utf-8") as f:
                f.write("series_id,timestamp,open,high,low,close,volume\n")
                f.write("IBM,2024-01-15T09:30:00,100,,99.5,100.5,1000\n")
                f.write("IBM,2024-01-15T10:00:00,100.5,101,,101.2,\n")
            records = FileLoader().load(path)
            self.assertIsNotNone(records)
            proc = TimeSeriesProcessor()
            outs = [proc.process_record(r, "time_series") for r in records]
            self.assertTrue(all(o is not None for o in outs))
            self.assertNotIn("high", outs[0]["measurements"])


class TestCLIConvert(unittest.TestCase):
    def test_cli_convert_json_to_parquet(self):
        from format_converter import FormatConverter

        data = [
            {
                "series_id": "AAPL",
                "timestamp": "2024-01-15T09:30:00",
                "measurements": {"open": 150.25},
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "in.json")
            dst = os.path.join(td, "out.parquet")
            with open(src, "w", encoding="utf-8") as f:
                json.dump(data, f)
            self.assertTrue(FormatConverter.convert(src, dst, input_format="json", output_format="parquet"))
            self.assertTrue(os.path.exists(dst))
            self.assertGreater(os.path.getsize(dst), 0)


class TestConfigSchema(unittest.TestCase):
    def test_schema_is_valid_json(self):
        schema_path = ROOT / "config.schema.json"
        self.assertTrue(schema_path.exists())
        with open(schema_path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data.get("title"), "VarioSync configuration")

    def test_example_config_secure_defaults(self):
        with open(ROOT / "config.example.json", encoding="utf-8") as f:
            example = json.load(f)
        auth = example["Authentication"]
        self.assertFalse(auth.get("development_mode"))
        self.assertTrue(auth.get("enforce_payment"))
        # Removed unused keys
        self.assertNotIn("auto_refresh", example.get("Display", {}))
        self.assertNotIn("enable_monitoring", example.get("Performance", {}))
        self.assertNotIn("cpu_limit", example.get("Performance", {}))
        self.assertIn("storage_endpoint", example.get("Data", {}))

    def test_example_config_loads(self):
        from config import Config

        cfg = Config(str(ROOT / "config.example.json"))
        self.assertEqual(cfg.get("Data.storage_backend"), "local")
        defaults = Config._get_default_config(cfg)
        self.assertNotIn("json_dir", defaults.get("Data", {}))
        self.assertNotIn("parquet_dir", defaults.get("Data", {}))
        self.assertNotIn("auto_refresh", defaults.get("Display", {}))
        self.assertNotIn("enable_monitoring", defaults.get("Performance", {}))
        self.assertNotIn("cpu_limit", defaults.get("Performance", {}))


if __name__ == "__main__":
    # Prefer pytest so importorskip works cleanly
    raise SystemExit(pytest.main([__file__, "-v"]))
