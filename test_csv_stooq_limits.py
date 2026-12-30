#!/usr/bin/env python3
"""Tests for CSV flat-row loading, header-only Stooq detect, and memory_limit surfacing."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestCsvFlatLoader(unittest.TestCase):
    def test_empty_non_price_cells_do_not_reject(self):
        from data_processor import TimeSeriesProcessor
        from file_loader import FileLoader

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "empty.csv"
            path.write_text(
                "series_id,timestamp,value,other\n"
                "A,2024-01-15T00:00:00,1,\n"
                "A,2024-01-15T01:00:00,2,\n"
            )
            records = FileLoader().load(str(path), file_format="csv")
            self.assertIsNotNone(records)
            self.assertEqual(len(records), 2)
            # Flat rows — no premature measurements with None
            self.assertNotIn("measurements", records[0])
            self.assertNotIn("other", records[0])
            proc = TimeSeriesProcessor()
            outs = [proc.process_record(r, "time_series") for r in records]
            self.assertTrue(all(o is not None for o in outs))
            self.assertEqual(outs[0]["measurements"]["value"], 1)
            self.assertNotIn("other", outs[0]["measurements"])

    def test_mixed_price_and_note_land_in_measurements(self):
        from data_processor import TimeSeriesProcessor
        from file_loader import FileLoader

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "fin.csv"
            path.write_text(
                "ticker,timestamp,open,close,note\n"
                "AAPL,2024-01-15T00:00:00,10,11,5\n"
            )
            records = FileLoader().load(str(path), file_format="csv")
            self.assertEqual(len(records), 1)
            row = records[0]
            self.assertEqual(row.get("open"), 10)
            self.assertEqual(row.get("close"), 11)
            self.assertEqual(row.get("note"), 5)
            self.assertNotIn("measurements", row)
            out = TimeSeriesProcessor().process_record(row, "time_series")
            self.assertIsNotNone(out)
            self.assertEqual(out["measurements"]["open"], 10)
            self.assertEqual(out["measurements"]["close"], 11)
            self.assertEqual(out["measurements"]["note"], 5)


class TestStooqHeaderOnly(unittest.TestCase):
    def test_filename_stooq_plain_content_is_txt(self):
        from file_loader import FileLoader

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "mystooq_data.txt"
            path.write_text("series_id\ttimestamp\tvalue\nA\t2024-01-01T00:00:00\t1\n")
            self.assertFalse(FileLoader.looks_like_stooq(str(path)))
            self.assertEqual(FileLoader.detect_format(str(path)), "txt")

    def test_header_detects_stooq_regardless_of_name(self):
        from file_loader import FileLoader

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "prices.txt"
            path.write_text(
                "TICKER,PER,DATE,TIME,OPEN,HIGH,LOW,CLOSE,VOL,OPENINT\n"
                "AAPL.US,D,20240115,000000,1,2,0.5,1.5,100,0\n"
            )
            self.assertTrue(FileLoader.looks_like_stooq(str(path)))
            self.assertEqual(FileLoader.detect_format(str(path)), "stooq")

    def test_generic_ticker_date_csv_header_on_txt_is_stooq(self):
        """Header TICKER+DATE is treated as Stooq for .txt (content-based)."""
        from file_loader import FileLoader

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "generic.txt"
            path.write_text("ticker,date,close\nAAPL,2024-01-15,100\n")
            self.assertTrue(FileLoader.looks_like_stooq(str(path)))
            self.assertEqual(FileLoader.detect_format(str(path)), "stooq")


class TestMemoryLimitSurfacing(unittest.TestCase):
    def _app_with_limit(self, td: Path, limit_mb: int):
        cfg = Path(td) / "config.json"
        data = Path(td) / "data"
        data.mkdir()
        cfg.write_text(
            json.dumps(
                {
                    "Data": {"storage_backend": "local", "csv_dir": str(data)},
                    "Logging": {"level": "WARNING", "file": str(Path(td) / "t.log")},
                    "Authentication": {
                        "development_mode": True,
                        "enforce_payment": False,
                        "require_license_validation": False,
                    },
                    "Performance": {"memory_limit": limit_mb},
                }
            )
        )
        from main import VariosyncApp

        return VariosyncApp(str(cfg))

    def test_process_sets_last_error_with_size_message(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            app = self._app_with_limit(td, 1)
            big = td / "big.json"
            big.write_text(
                '{"series_id":"X","timestamp":"2024-01-01T00:00:00",'
                '"measurements":{"v":1},"pad":"' + ("x" * (1024 * 1024)) + '"}'
            )
            self.assertFalse(app.process_data_file(str(big), "time_series"))
            self.assertIsNotNone(app.last_error)
            self.assertIn("exceeds Performance.memory_limit", app.last_error)
            self.assertIn("MB", app.last_error)

    def test_convert_rejects_oversized_with_last_error(self):
        from format_converter import FormatConverter

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            big = td / "big.json"
            big.write_text(
                '[{"series_id":"X","timestamp":"2024-01-01T00:00:00",'
                '"measurements":{"v":1},"pad":"' + ("x" * (1024 * 1024)) + '"}]'
            )
            out = td / "out.parquet"
            ok = FormatConverter.convert(
                str(big), str(out), input_format="json", output_format="parquet", max_file_size_mb=1
            )
            self.assertFalse(ok)
            self.assertIsNotNone(FormatConverter.last_error)
            self.assertIn("exceeds Performance.memory_limit", FormatConverter.last_error)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
