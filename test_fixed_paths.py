#!/usr/bin/env python3
"""
Unit/integration tests for flat-row processing, Arrow round-trip,
nested-metadata exports, DuckDB empty-tempfile export, and CLI convert.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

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

    def test_normalize_preserves_nested(self):
        from record_utils import normalize_to_nested_record

        nested = normalize_to_nested_record(SAMPLE_NESTED[0])
        self.assertEqual(nested["measurements"]["open"], 150.25)
        self.assertEqual(nested["metadata"]["exchange"], "NASDAQ")

    def test_normalize_drops_empty_cells(self):
        from record_utils import normalize_to_nested_record

        nested = normalize_to_nested_record(FLAT_ROWS[1])
        self.assertNotIn("high", nested["measurements"])
        self.assertNotIn("low", nested["measurements"])
        self.assertEqual(nested["measurements"]["close"], 382.5)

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
        out = proc.process_record(SAMPLE_NESTED[0], "time_series")
        self.assertIsNotNone(out)
        self.assertEqual(out["series_id"], "AAPL")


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

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.arrow")
            self.assertTrue(FileExporter.export(SAMPLE_NESTED, path, "arrow"))
            records = FileLoader().load(path)
            self.assertIsNotNone(records)
            self.assertGreaterEqual(len(records), 1)
            # Flat columns after Arrow load should process cleanly
            from data_processor import TimeSeriesProcessor

            proc = TimeSeriesProcessor()
            processed = [proc.process_record(r, "time_series") for r in records]
            self.assertTrue(all(p is not None for p in processed))


class TestDuckDBEmptyTempfile(unittest.TestCase):
    def test_duckdb_export_on_empty_named_tempfile(self):
        from file_exporter import FileExporter

        with tempfile.NamedTemporaryFile(suffix=".duckdb", delete=False) as tmp:
            path = tmp.name
            # leave empty file (bug that previously failed)
        try:
            self.assertTrue(FileExporter.export(SAMPLE_NESTED, path, "duckdb"))
            self.assertGreater(os.path.getsize(path), 0)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass


class TestNestedMetadataExports(unittest.TestCase):
    def test_sqlite_export(self):
        from file_exporter import FileExporter

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.sqlite")
            self.assertTrue(FileExporter.export(SAMPLE_NESTED, path, "sqlite"))
            conn = sqlite3.connect(path)
            rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            conn.close()
            self.assertTrue(rows)

    def test_hdf5_export(self):
        from file_exporter import FileExporter

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.h5")
            ok = FileExporter.export(SAMPLE_NESTED, path, "h5")
            self.assertTrue(ok)

    def test_avro_export(self):
        from file_exporter import FileExporter

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.avro")
            ok = FileExporter.export(SAMPLE_NESTED, path, "avro")
            self.assertTrue(ok)

    def test_zarr_export(self):
        from file_exporter import FileExporter

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "out.zarr")
            ok = FileExporter.export(SAMPLE_NESTED, path, "zarr")
            self.assertTrue(ok)


class TestFlatTabularInputs(unittest.TestCase):
    def _roundtrip_process(self, fmt: str, suffix: str):
        from data_processor import TimeSeriesProcessor
        from file_exporter import FileExporter
        from file_loader import FileLoader

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, f"flat{suffix}")
            # Export nested (flattening happens in exporter), then load & process
            self.assertTrue(FileExporter.export(SAMPLE_NESTED, path, fmt))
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

        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "in.json")
            dst = os.path.join(td, "out.parquet")
            with open(src, "w", encoding="utf-8") as f:
                json.dump(SAMPLE_NESTED, f)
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

    def test_example_config_loads(self):
        from config import Config

        cfg = Config(str(ROOT / "config.example.json"))
        self.assertEqual(cfg.get("Data.storage_backend"), "local")
        # unused json_dir/parquet_dir should not be required defaults
        defaults = Config._get_default_config(cfg)
        self.assertNotIn("json_dir", defaults.get("Data", {}))
        self.assertNotIn("parquet_dir", defaults.get("Data", {}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
