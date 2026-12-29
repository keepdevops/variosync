# VarioSync

Convert time-series and financial data into ML-ready formats.

VarioSync loads series from common file types, validates and normalizes records, then stores or exports them—especially to columnar formats such as Parquet, Feather, Arrow, and DuckDB. It ships a CLI (`main.py`) and an optional NiceGUI dashboard (`run_nicegui.py`).

**Owner:** Bret Kuhne, Coficube LLC  
**Product page:** https://keepdevops.github.io/variosync/

## What it does

- Load `time_series` or `financial` (OHLCV) records
- Normalize timestamps to ISO 8601 and validate before save
- Convert between supported formats via `FileLoader`, `FileExporter`, and `FormatConverter`
- Persist through `StorageFactory`: **local** filesystem (default), **S3**, or **Wasabi**
- Optional NiceGUI UI for upload, storage browse, export, and visualization
- Optional cloud integrations (Supabase auth, Redis, Modal) when configured—not required for local CLI use

## Working formats (`requirements.txt`)

These match the loader/exporter implementations and the packages in `requirements.txt` (pandas, pyarrow, duckdb, openpyxl, and the stdlib).

### Inputs (load)

`json`, `jsonl`, `csv`, `txt`, `stooq`, `parquet`, `feather`, `arrow`, `duckdb`, `xlsx`, `sqlite`

Stooq files are usually `.txt`; pass `--file-format stooq` (or choose Stooq in the UI) so they are not treated as plain text.

### Outputs (export)

`parquet`, `feather`, `arrow`, `orc`, `duckdb`, `json`, `jsonl`, `csv`, `txt`, `xlsx`, `sqlite`, `stooq`, `influxdb` (line protocol), `opentsdb`, `prometheus` (**JSON** structure, not remote-write protobuf), `timescaledb` (SQL file), `questdb` (ILP), `tdengine` (SQL), `victoriametrics` (JSON), `tsfile` (JSON fallback without the optional `tsfile` package), `gzip`, `bzip2`, `zip`, `tar`

### Optional extras

Code paths exist; install the named package first:

| Format | Extra package |
| --- | --- |
| HDF5 (`.h5`) | `tables` |
| Avro | `fastavro` |
| MessagePack | `msgpack` |
| Zstandard compression | `zstandard` |
| NetCDF | `netCDF4` |
| Zarr | `zarr` |
| FITS | `astropy` |
| XLS input | `xlrd` |

Legacy XLS **export** calls `xlwt`, which pandas 2+ no longer supports—do not rely on it with the current requirements.

Names may appear in format registries that are not fully implemented as loaders (for example Avro/ORC/MessagePack **input**, and compressed-archive **input**). Prefer the lists above.

## Storage backends

`StorageFactory` supports:

- `local` — filesystem under the configured data directory (default)
- `s3` — Amazon S3 (via boto3)
- `wasabi` — S3-compatible Wasabi

Unknown backend names fall back to local. Supabase is used for auth/DB helpers when configured; it is **not** a `StorageFactory` backend.

## Installation

Recommended on all platforms, including Apple Silicon:

```bash
pip install -r requirements.txt
cp config.example.json config.json
```

For local use without cloud auth, set in `config.json`:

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

```bash
python3 main.py --process-file sample_data.json --record-type time_series
python3 main.py --process-file financial_sample.json --record-type financial
python3 main.py --process-file data.txt --file-format stooq --record-type financial
```

With license auth (when Supabase auth is configured):

```bash
python3 main.py --process-file sample_data.json --license-key "<your-key>" --required-hours 0.1
```

Programmatic:

```python
from main import VariosyncApp

app = VariosyncApp("config.json")
app.process_data_file("sample_data.json", record_type="time_series")
```

## Dashboard (NiceGUI)

```bash
python3 run_nicegui.py
```

Default URL: `http://0.0.0.0:8080` (override with `PORT` / `NICEGUI_PORT` and `HOST` / `NICEGUI_HOST`).

The dashboard loads Gridstack and Plotly from public CDNs, so it needs network access for those assets.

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
- `Data.csv_dir` / related paths — local data directories
- `Data.storage_bucket` — object-store bucket when using S3/Wasabi
- `Logging.level`, `Logging.file`
- `Supabase.url`, `Supabase.key`, `Supabase.require_supabase` — optional cloud auth/DB
- `Authentication.development_mode`, `Authentication.enforce_payment`, `Authentication.method`

Schema details: `variosync.json`. Example: `config.example.json`.

## Environment variables (names only)

None are required for local filesystem CLI processing. Common names the code reads:

- Config path: `VARIOSYNC_CONFIG`
- Supabase: `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_ROLE_KEY`
- Object storage: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL`, `AWS_BUCKET_NAME`
- Wasabi aliases (integrations helper): `WASABI_ACCESS_KEY_ID`, `WASABI_SECRET_ACCESS_KEY`, `WASABI_ENDPOINT`, `WASABI_BUCKET`
- Redis: `REDIS_URL` (also `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` for the Upstash helper)
- Modal: `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`
- NiceGUI: `PORT`, `HOST`, `NICEGUI_PORT`, `NICEGUI_HOST`, `NICEGUI_RELOAD`, `STORAGE_SECRET`
- Logging: `LOG_LEVEL`, `LOG_FILE`

See [ENV_VARS.md](ENV_VARS.md) for deployment-oriented notes. Do not commit real secrets.

## Offline / air-gap scope

- **Supported offline:** CLI processing and format conversion with `storage_backend: local` and auth bypassed (`development_mode` / payment not enforced), after dependencies are installed on the machine.
- **Not fully offline:** the NiceGUI dashboard (CDN JavaScript/CSS). Optional cloud auth, object storage, Redis, and Modal need network and credentials when used.

## Known limitations

- Dashboard data-cleaning UI calls `DataCleaner` but wires limited operation parameters; treat cleaning as a helper, not a complete pipeline UI.
- Some format names in code registries lack working loaders or need optional packages (see formats above).
- Prometheus export is JSON-compatible, not binary remote-write protobuf.
- Default Docker Compose image is not the production dashboard image—use `Dockerfile.production` for the UI.
- `environment-arm64.yml` alone is incomplete relative to `requirements.txt` (missing at least `python-dotenv` and `openpyxl`).

## License

Apache License 2.0 — Copyright 2026 Bret Kuhne, Coficube LLC

See [LICENSE](LICENSE). Product page: https://keepdevops.github.io/variosync/
