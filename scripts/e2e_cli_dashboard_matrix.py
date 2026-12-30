#!/usr/bin/env python3
"""
CLI end-to-end matrix: --convert and --process-file for documented formats.
Writes /tmp/variosync_cli_matrix.json
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SAMPLE = [
    {
        "series_id": "AAPL",
        "timestamp": "2024-01-15T09:30:00Z",
        "measurements": {
            "open": 150.25,
            "high": 152.30,
            "low": 149.80,
            "close": 151.50,
            "volume": 1000000,
        },
        "metadata": {"exchange": "NASDAQ"},
    },
    {
        "series_id": "AAPL",
        "timestamp": "2024-01-15T10:00:00+05:00",
        "measurements": {
            "open": 151.50,
            "high": 153.20,
            "low": 151.00,
            "close": 152.75,
            "volume": 1200000,
        },
        "metadata": {"exchange": "NASDAQ"},
    },
]

# Documented core outputs (requirements.txt)
CORE_EXPORT = [
    "parquet", "feather", "arrow", "orc", "duckdb", "json", "jsonl", "csv", "txt",
    "xlsx", "sqlite", "stooq", "influxdb", "opentsdb", "prometheus", "timescaledb",
    "questdb", "tdengine", "victoriametrics", "tsfile", "gzip", "bzip2", "zip", "tar",
]
# Documented inputs that should process via CLI
CORE_PROCESS = [
    "json", "jsonl", "csv", "txt", "stooq", "parquet", "feather", "arrow", "duckdb",
    "xlsx", "sqlite",
]
OPTIONAL_EXPORT = ["h5", "avro", "msgpack", "zstandard", "netcdf", "zarr", "fits"]


def _env(td: Path) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = f"/tmp/vspkgs:/tmp/vsextra:{ROOT}:{env.get('PYTHONPATH', '')}"
    cfg = {
        "Data": {
            "storage_backend": "local",
            "csv_dir": str(td / "cli_data"),
            "storage_endpoint": None,
        },
        "Logging": {"level": "WARNING", "file": str(td / "cli.log")},
        "Authentication": {
            "development_mode": True,
            "enforce_payment": False,
            "require_license_validation": False,
        },
    }
    cfg_path = td / "config.json"
    cfg_path.write_text(json.dumps(cfg))
    env["VARIOSYNC_CONFIG"] = str(cfg_path)
    return env


def run_cli(args, env, timeout=90):
    cmd = [sys.executable, str(ROOT / "main.py"), *args]
    p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return p


def main():
    from file_exporter import FileExporter

    report = {"convert": {}, "process": {}, "optional_convert": {}}
    with tempfile.TemporaryDirectory(prefix="vs_cli_") as td:
        td = Path(td)
        env = _env(td)
        json_path = td / "sample.json"
        json_path.write_text(json.dumps(SAMPLE))

        # Seed files for each processable format via exporter
        seeds = {"json": json_path}
        for fmt in CORE_PROCESS:
            if fmt == "json":
                continue
            info = FileExporter.get_format_info(fmt) or {"ext": f".{fmt}"}
            path = td / f"seed_{fmt}{info['ext']}"
            kwargs = {}
            ok = FileExporter.export(SAMPLE, str(path), fmt, **kwargs)
            if ok and path.exists():
                seeds[fmt] = path

        for fmt in CORE_EXPORT:
            info = FileExporter.get_format_info(fmt) or {"ext": f".{fmt}"}
            dest = td / f"out_{fmt}{info['ext']}"
            # remove empty precreate issues for duckdb etc — CLI convert creates dest
            args = [
                "--convert", str(json_path), str(dest),
                "--input-format", "json",
                "--output-format", fmt,
            ]
            try:
                p = run_cli(args, env)
                # zarr is a directory
                exists = dest.exists() or dest.is_dir()
                report["convert"][fmt] = {
                    "ok": p.returncode == 0 and exists,
                    "returncode": p.returncode,
                    "stderr": (p.stderr or "")[-300:],
                }
            except Exception as e:
                report["convert"][fmt] = {"ok": False, "error": str(e)}

        for fmt in OPTIONAL_EXPORT:
            info = FileExporter.get_format_info(fmt) or {"ext": f".{fmt}"}
            dest = td / f"opt_{fmt}{info['ext']}"
            args = [
                "--convert", str(json_path), str(dest),
                "--input-format", "json",
                "--output-format", fmt,
            ]
            try:
                p = run_cli(args, env)
                exists = dest.exists() or dest.is_dir()
                report["optional_convert"][fmt] = {
                    "ok": p.returncode == 0 and exists,
                    "returncode": p.returncode,
                    "stderr": (p.stderr or "")[-300:],
                }
            except Exception as e:
                report["optional_convert"][fmt] = {"ok": False, "error": str(e)}

        for fmt, path in seeds.items():
            args = ["--process-file", str(path), "--record-type", "time_series", "--file-format", fmt]
            if fmt == "stooq":
                args = ["--process-file", str(path), "--record-type", "financial", "--file-format", "stooq"]
            try:
                p = run_cli(args, env)
                report["process"][fmt] = {
                    "ok": p.returncode == 0,
                    "returncode": p.returncode,
                    "stderr": (p.stderr or "")[-400:],
                    "stdout": (p.stdout or "")[-400:],
                }
            except Exception as e:
                report["process"][fmt] = {"ok": False, "error": str(e)}

    print("=" * 72)
    print(f"{'FORMAT':20} {'CONVERT':10} {'PROCESS':10}")
    print("=" * 72)
    all_fmts = sorted(set(CORE_EXPORT) | set(CORE_PROCESS))
    for fmt in all_fmts:
        c = report["convert"].get(fmt, {})
        p = report["process"].get(fmt, {})
        c_s = "PASS" if c.get("ok") else ("N/A" if fmt not in CORE_EXPORT else "FAIL")
        p_s = "PASS" if p.get("ok") else ("N/A" if fmt not in CORE_PROCESS else "FAIL")
        print(f"{fmt:20} {c_s:10} {p_s:10}")
    print("\nOptional convert:")
    for fmt, r in report["optional_convert"].items():
        print(f"  {fmt:18} {'PASS' if r.get('ok') else 'FAIL'}")

    out = Path("/tmp/variosync_cli_matrix.json")
    out.write_text(json.dumps(report, indent=2))
    print(f"\nWrote {out}")
    fails = [f for f, r in report["convert"].items() if not r.get("ok")]
    fails += [f for f, r in report["process"].items() if not r.get("ok")]
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
