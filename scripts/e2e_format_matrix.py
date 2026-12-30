#!/usr/bin/env python3
"""
End-to-end format matrix: export → load (when loader exists) → process.
Also exercises CLI --convert and --process-file for core formats.
Writes a JSON report to /tmp/variosync_format_matrix.json
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SAMPLE = [
    {
        "series_id": "AAPL",
        "timestamp": "2024-01-15T09:30:00",
        "measurements": {
            "open": 150.25,
            "high": 152.30,
            "low": 149.80,
            "close": 151.50,
            "volume": 1000000,
        },
        "metadata": {"exchange": "NASDAQ", "tags": ["equity"]},
    },
    {
        "series_id": "AAPL",
        "timestamp": "2024-01-15T10:00:00",
        "measurements": {
            "open": 151.50,
            "high": 153.20,
            "low": 151.00,
            "close": 152.75,
            "volume": 1200000,
        },
        "metadata": {"exchange": "NASDAQ", "tags": ["equity"]},
    },
]

# Formats that FileLoader can load by extension / name
LOADABLE = {
    "json", "jsonl", "csv", "txt", "stooq", "parquet", "feather", "arrow",
    "duckdb", "xlsx", "sqlite", "h5",
}


def try_export(fmt: str, out_path: Path) -> dict:
    from file_exporter import FileExporter

    result = {"format": fmt, "export": False, "error": None}
    try:
        kwargs = {}
        if fmt in ("gzip", "bzip2", "zstandard"):
            kwargs["base_format"] = "json"
        ok = FileExporter.export(SAMPLE, str(out_path), fmt, **kwargs)
        result["export"] = bool(ok)
        if ok and out_path.exists():
            # directories (zarr) or files
            if out_path.is_dir():
                result["size"] = sum(p.stat().st_size for p in out_path.rglob("*") if p.is_file())
            else:
                result["size"] = out_path.stat().st_size
        elif ok:
            result["export"] = False
            result["error"] = "export returned True but path missing"
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
    return result


def try_load_and_process(fmt: str, path: Path) -> dict:
    from data_processor import TimeSeriesProcessor
    from file_loader import FileLoader

    result = {"load": False, "process": False, "records": 0, "error": None}
    if fmt not in LOADABLE:
        result["error"] = "no loader documented/implemented"
        return result
    try:
        records = FileLoader().load(str(path), file_format=fmt if fmt != "h5" else "h5")
        if records is None:
            result["error"] = "loader returned None"
            return result
        result["load"] = True
        result["records"] = len(records)
        proc = TimeSeriesProcessor()
        outs = [proc.process_record(r, "time_series") for r in records]
        result["process"] = all(o is not None for o in outs) and len(outs) > 0
        if not result["process"]:
            result["error"] = "one or more records failed process_record"
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
    return result


def cli_convert(src: Path, dst: Path, in_fmt: str, out_fmt: str) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = f"/tmp/vspkgs:/tmp/vsextra:{ROOT}:{env.get('PYTHONPATH','')}"
    cmd = [
        sys.executable, str(ROOT / "main.py"),
        "--convert", str(src), str(dst),
        "--input-format", in_fmt,
        "--output-format", out_fmt,
    ]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60)
        return {
            "ok": p.returncode == 0 and dst.exists(),
            "returncode": p.returncode,
            "stdout": (p.stdout or "")[-500:],
            "stderr": (p.stderr or "")[-500:],
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def cli_process(path: Path, record_type: str = "time_series", file_format: str | None = None) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = f"/tmp/vspkgs:/tmp/vsextra:{ROOT}:{env.get('PYTHONPATH','')}"
    # Use a throwaway config with local storage
    cfg = {
        "Data": {"storage_backend": "local", "csv_dir": str(path.parent / "cli_data")},
        "Logging": {"level": "WARNING", "file": str(path.parent / "cli.log")},
        "Authentication": {
            "development_mode": True,
            "enforce_payment": False,
            "require_license_validation": False,
        },
    }
    cfg_path = path.parent / "cli_config.json"
    cfg_path.write_text(json.dumps(cfg))
    env["VARIOSYNC_CONFIG"] = str(cfg_path)
    cmd = [
        sys.executable, str(ROOT / "main.py"),
        "--process-file", str(path),
        "--record-type", record_type,
    ]
    if file_format:
        cmd += ["--file-format", file_format]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=90)
        return {
            "ok": p.returncode == 0,
            "returncode": p.returncode,
            "stdout": (p.stdout or "")[-500:],
            "stderr": (p.stderr or "")[-500:],
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def main():
    from file_exporter import FileExporter

    formats = sorted(FileExporter.get_supported_formats())
    report = {"exports": {}, "loads": {}, "cli": {}, "notes": []}

    with tempfile.TemporaryDirectory(prefix="vs_e2e_") as td:
        td = Path(td)
        # Seed JSON/CSV for CLI
        json_path = td / "sample.json"
        json_path.write_text(json.dumps(SAMPLE))
        csv_path = td / "sample.csv"
        csv_path.write_text(
            "series_id,timestamp,open,high,low,close,volume\n"
            "IBM,2024-01-15T09:30:00,100,,99.5,100.5,1000\n"
            "IBM,2024-01-15T10:00:00,100.5,101,,101.2,1100\n"
        )

        for fmt in formats:
            info = FileExporter.get_format_info(fmt) or {"ext": f".{fmt}"}
            ext = info.get("ext", f".{fmt}")
            out_path = td / f"out_{fmt}{ext}"
            exp = try_export(fmt, out_path)
            report["exports"][fmt] = exp
            if exp.get("export"):
                load = try_load_and_process(fmt, out_path)
                report["loads"][fmt] = load
            else:
                report["loads"][fmt] = {"load": False, "process": False, "error": "export failed"}

        # CLI convert
        parquet_out = td / "cli_out.parquet"
        report["cli"]["convert_json_parquet"] = cli_convert(json_path, parquet_out, "json", "parquet")

        # CLI process nested JSON + flat CSV
        report["cli"]["process_json"] = cli_process(json_path, "time_series")
        report["cli"]["process_csv"] = cli_process(csv_path, "time_series", "csv")

        # Arrow round-trip via CLI convert
        arrow_out = td / "cli_out.arrow"
        report["cli"]["convert_json_arrow"] = cli_convert(json_path, arrow_out, "json", "arrow")
        if arrow_out.exists():
            report["cli"]["process_arrow"] = cli_process(arrow_out, "time_series", "arrow")

    # Summarize
    print("=" * 72)
    print(f"{'FORMAT':20} {'EXPORT':8} {'LOAD':8} {'PROCESS':8} NOTE")
    print("=" * 72)
    for fmt in formats:
        e = report["exports"][fmt]
        l = report["loads"].get(fmt, {})
        note = ""
        if not e.get("export"):
            note = e.get("error") or "export fail"
        elif fmt not in LOADABLE:
            note = "export-only"
        elif not l.get("load"):
            note = l.get("error") or "load fail"
        elif not l.get("process"):
            note = l.get("error") or "process fail"
        print(
            f"{fmt:20} "
            f"{'PASS' if e.get('export') else 'FAIL':8} "
            f"{'PASS' if l.get('load') else ('N/A' if fmt not in LOADABLE else 'FAIL'):8} "
            f"{'PASS' if l.get('process') else ('N/A' if fmt not in LOADABLE else 'FAIL'):8} "
            f"{(note or '')[:40]}"
        )

    print("\nCLI:")
    for k, v in report["cli"].items():
        print(f"  {k}: {'PASS' if v.get('ok') else 'FAIL'} {v.get('error') or v.get('returncode')}")

    out = Path("/tmp/variosync_format_matrix.json")
    out.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
