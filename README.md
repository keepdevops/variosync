# VarioSync

Convert time-series and financial data into ML-ready formats.

VarioSync loads series from common file types, validates and normalizes records (including flat tabular rows), then stores or exports them—especially to columnar formats such as Parquet, Feather, Arrow, and DuckDB. It ships a CLI (`main.py`) and an optional NiceGUI dashboard (`run_nicegui.py`).

**Owner:** Bret Kuhne, Coficube LLC  
**Product page:** https://keepdevops.github.io/variosync/

## What it does

- Load `time_series` or `financial` (OHLCV) records
- Accept nested JSON **or** flat tabular rows (Parquet, Feather, DuckDB, XLSX, SQLite, CSV with empty cells); map flat non-timestamp fields into `measurements` (records that already have a non-empty `measurements` object pass through unchanged)
- Normalize timestamps to ISO 8601 (offset/`Z` → UTC) and validate before save
- Convert between supported formats via `FileLoader`, `FileExporter`, and `FormatConverter` (also exposed as CLI `--convert`)
- Persist through `StorageFactory`: **local** filesystem (default), **S3**, or **Wasabi**
- Optional NiceGUI UI for upload, storage browse, multi-record export, and visualization
- Optional cloud integrations (Supabase auth, Redis, Modal) when configured—not required for local CLI use

## Working formats (verified)

End-to-end tested after `pip install -r requirements.txt` (pandas, pyarrow, duckdb, openpyxl, and the stdlib). Nested metadata is flattened/serialized for tabular backends (SQLite, HDF5, Avro).

### Inputs (load + process)

`json`, `jsonl`, `csv`, `txt`, `stooq`, `parquet`, `feather`, `arrow`, `duckdb`, `xlsx`, `sqlite`

Stooq files are usually `.txt`; pass `--file-format stooq` (or choose Stooq in the UI) so they are not treated as plain text. VarioSync’s own `.arrow` IPC stream exports reload correctly.

### Outputs (export)

`parquet`, `feather`, `arrow`, `orc`, `duckdb`, `json`, `jsonl`, `csv`, `txt`, `xlsx`, `sqlite`, `stooq`, `influxdb` (line protocol), `opentsdb`, `prometheus` (**JSON** structure, not remote-write protobuf), `timescaledb` (SQL file), `questdb` (ILP), `tdengine` (SQL), `victoriametrics` (JSON), `tsfile` (JSON fallback without the optional `tsfile` package), `gzip`, `bzip2`, `zip`, `tar`

### Optional extras

Install the named package first. These passed when the extra was present:

| Format | Extra package | Notes |
| --- | --- | --- |
| HDF5 (`.h5`) load/export | `tables` | Nested metadata serialized |
| Avro export | `fastavro` | Nested metadata flattened |
| MessagePack export | `msgpack` | Export only |
| Zstandard compression | `zstandard` | |
| NetCDF export | `netCDF4` | Export only |
| Zarr export | `zarr` | Works with Zarr 3 (`create_array` / `BloscCodec`) |
| FITS export | `astropy` | Export only |

**Not supported with current pandas:** XLS **export** (`xlwt` writer removed). XLS **input** needs `xlrd` and is not in the verified core set. Avro/ORC/MessagePack/NetCDF/Zarr/FITS **input** loaders are not verified.

## Storage backends

`StorageFactory` supports:

- `local` — filesystem under the configured data directory (default)
- `s3` — Amazon S3 (via boto3)
- `wasabi` — S3-compatible Wasabi

Set `AWS_ENDPOINT_URL` (or `WASABI_ENDPOINT`) for Wasabi / other S3-compatible endpoints. Unknown backend names fall back to local. Supabase is used for auth/DB helpers when configured; it is **not** a `StorageFactory` backend.

## Installation

Recommended on all platforms, including Apple Silicon:

```bash
pip install -r requirements.txt
cp config.example.json config.json
```

`config.example.json` ships **secure defaults**: `Authentication.development_mode: false` and `enforce_payment: true`. `install.sh` copies that file as-is and does **not** enable local bypass.

### Local / development mode (opt-in)

For local CLI use without Supabase auth, edit `config.json`:

- `Data.storage_backend`: `"local"`
- `Authentication.development_mode`: `true`
- `Authentication.enforce_payment`: `false`

### Apple Silicon

Prefer `pip install -r requirements.txt`.  
`run_nicegui.py` sets multiprocessing to `spawn` on macOS (M1/M2/M3).

If you start from `environment-arm64.yml`, also install packages the conda file omits (or finish with the full requirements file):

```bash
conda env create -f environment-arm64.yml
conda activate nicegui-env
pip install python-dotenv openpyxl
# or: pip install -r requirements.txt
```

## CLI usage

Process a file (no license check unless you pass `--license-key`):

```bash
python3 main.py --process-file sample_data.json --record-type time_series
python3 main.py --process-file financial_sample.json --record-type financial
python3 main.py --process-file data.txt --file-format stooq --record-type financial
```

Convert formats (`FormatConverter`):

```bash
python3 main.py --convert sample_data.json out.parquet --input-format json --output-format parquet
python3 main.py --convert in.csv out.arrow --input-format csv --output-format arrow
```

With license auth (only when `--license-key` is set; needs Supabase auth configured):

```bash
python3 main.py --process-file sample_data.json --license-key "<your-key>" --required-hours 0.1
```

Programmatic:

```python
from main import VariosyncApp
from format_converter import FormatConverter

app = VariosyncApp("config.json")
app.process_data_file("sample_data.json", record_type="time_series")

FormatConverter.convert(
    "sample_data.json",
    "out.parquet",
    input_format="json",
    output_format="parquet",
)
```

## Dashboard (NiceGUI)

```bash
python3 run_nicegui.py
```

Default URL: `http://0.0.0.0:8080` (override with `PORT` / `NICEGUI_PORT` and `HOST` / `NICEGUI_HOST`).

The dashboard loads Gridstack and Plotly from public CDNs, so it needs network access for those assets. Storage browser can export a single file or **Export all** combined records (including DuckDB). Export-all uses `Data.export_all_file_limit` / `VARIOSYNC_EXPORT_ALL_LIMIT` and warns in the UI when truncated. Zarr exports download as a `.zarr.zip` archive. Stooq `.txt` uploads are sniffed and the format selector is set to `stooq` automatically when headers look like Stooq.

## Docker

Build and run the **dashboard** image with `Dockerfile.production` (starts `run_nicegui.py`):

```bash
docker build -f Dockerfile.production -t variosync .
docker run --rm -p 8080:8080 variosync
```

The default `Dockerfile` / `docker-compose.yml` path runs `python main.py` and is not the dashboard service.

## Configuration

Copy `config.example.json` to `config.json`. Important keys:

- `Data.storage_backend` — `local` | `s3` | `wasabi`
- `Data.csv_dir` — local data directory
- `Data.storage_bucket` — object-store bucket when using S3/Wasabi
- `Data.storage_endpoint` — S3-compatible endpoint (Wasabi etc.); overridden by `AWS_ENDPOINT_URL` / `WASABI_ENDPOINT` when set
- `Data.export_all_file_limit` — max storage files scanned by dashboard **Export all** (default 5000); overridden by `VARIOSYNC_EXPORT_ALL_LIMIT`. The UI warns when the cap truncates the scan.
- `Logging.level`, `Logging.file`
- `Performance.memory_limit` — **enforced** max input file size in MB for process/load (settings label: “Max input file size”). Oversized files are rejected with a clear error.
- `Supabase.url`, `Supabase.key`, `Supabase.require_supabase` — optional cloud auth/DB
- `Authentication.development_mode` (opt-in local bypass; default **false**), `enforce_payment` (default **true**), `require_license_validation`

Unused keys removed (not read by the app): `Display.auto_refresh`, `Performance.enable_monitoring`, `Performance.cpu_limit`.

JSON Schema: `config.schema.json`. Example: `config.example.json`.

## Environment variables (names only)

None are required for local filesystem CLI processing. Common names the code reads:

- Config path: `VARIOSYNC_CONFIG`
- Supabase: `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_ROLE_KEY`
- Object storage: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL`, `AWS_BUCKET_NAME`
- Wasabi: use `AWS_ENDPOINT_URL` (e.g. `https://s3.us-east-1.wasabisys.com`); aliases `WASABI_ACCESS_KEY_ID`, `WASABI_SECRET_ACCESS_KEY`, `WASABI_ENDPOINT`, `WASABI_BUCKET` also work in the integrations helper
- Redis: `REDIS_URL` (also `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` for the Upstash helper)
- Modal: `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`
- NiceGUI: `PORT`, `HOST`, `NICEGUI_PORT`, `NICEGUI_HOST`, `NICEGUI_RELOAD`, `STORAGE_SECRET`
- Logging: `LOG_LEVEL`, `LOG_FILE`

See [ENV_VARS.md](ENV_VARS.md) for deployment-oriented notes. Do not commit real secrets.

## Offline / air-gap scope

- **Supported offline:** CLI processing and format conversion with `storage_backend: local` and without `--license-key`, after dependencies are installed on the machine.
- **Not fully offline:** the NiceGUI dashboard (CDN JavaScript/CSS). Optional cloud auth, object storage, Redis, and Modal need network and credentials when used.

## Known limitations

- Dashboard data-cleaning UI calls `DataCleaner` but wires limited operation parameters; treat cleaning as a helper, not a complete pipeline UI.
- Some format names in code registries lack working loaders or need optional packages (see formats above).
- Prometheus export is JSON-compatible, not binary remote-write protobuf.
- Default Docker Compose image is not the production dashboard image—use `Dockerfile.production` for the UI.
- `environment-arm64.yml` alone is incomplete relative to `requirements.txt` (missing at least `python-dotenv` and `openpyxl`).
- Legacy XLS export is broken with current pandas.

## Tests

Install dev dependencies (includes pytest), then run:

```bash
pip install -r requirements-dev.txt
python3 -m pytest test_fixed_paths.py test_export_all_and_limits.py test_csv_stooq_limits.py test_upload_queue.py -v
python3 scripts/e2e_format_matrix.py
```

## License

Apache License 2.0 — Copyright 2026 Bret Kuhne, Coficube LLC

See [LICENSE](LICENSE). Product page: https://keepdevops.github.io/variosync/
