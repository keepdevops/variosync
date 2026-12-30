"""
Dialog Cards Module
Card versions of dialogs that can be used as floating, resizable windows.
These are converted from the modal dialogs in nicegui_app/dialogs.py.
"""
import json
from datetime import datetime
from pathlib import Path

from nicegui import ui
from logger import get_logger
from nicegui_app import get_app_instance
from nicegui_app.dialogs import get_api_presets, get_api_categories

logger = get_logger()


def create_user_info_card(panels_grid):
    """Create User Info card."""
    with panels_grid:
        with ui.card().classes("w-full").props("data-section='user_info'"):
            ui.label("User Information").classes("text-xl font-semibold mb-4")

            app = get_app_instance()

            user_id = None
            user_email = None
            hours_remaining = None
            account_status = "Not authenticated"

            if app.auth_manager and app.auth_manager.supabase_client:
                try:
                    account_status = "Connected to Supabase"
                except Exception as e:
                    logger.debug(f"Could not get user info: {e}")

            with ui.column().classes("w-full gap-3"):
                # Account Status
                with ui.card().classes("w-full p-4"):
                    ui.label("Account Status").classes("text-sm font-semibold mb-2")
                    ui.label(f"Status: {account_status}").classes("text-sm")
                    if user_email:
                        ui.label(f"Email: {user_email}").classes("text-sm")
                    if user_id:
                        ui.label(f"User ID: {user_id[:8]}...").classes("text-sm text-gray-500")

                # Hours Balance
                with ui.card().classes("w-full p-4"):
                    ui.label("Hours Balance").classes("text-sm font-semibold mb-2")
                    if hours_remaining is not None:
                        ui.label(f"Remaining: {hours_remaining:.2f} hours").classes("text-lg font-bold text-green-600")
                    else:
                        ui.label("Hours balance not available").classes("text-sm text-gray-500")
                        ui.label("Connect to Supabase and authenticate to view balance").classes("text-xs text-gray-400")

                # System Status
                with ui.card().classes("w-full p-4"):
                    ui.label("System Status").classes("text-sm font-semibold mb-2")
                    ui.label(f"Storage: {'Available' if app.storage else 'Not configured'}").classes("text-sm")
                    ui.label(f"Auth Manager: {'Available' if app.auth_manager else 'Not configured'}").classes("text-sm")
                    if app.storage:
                        try:
                            keys = app.storage.list_keys()
                            ui.label(f"Data Sources: {len(keys)} files").classes("text-sm")
                        except:
                            ui.label("Data Sources: Unable to count").classes("text-sm")

                # Configuration Info
                with ui.card().classes("w-full p-4"):
                    ui.label("Configuration").classes("text-sm font-semibold mb-2")
                    storage_backend = app.config.get('Data', {}).get('storage_backend', 'local')
                    ui.label(f"Storage Backend: {storage_backend}").classes("text-sm")
                    if app.auth_manager:
                        enforce_payment = app.config.get('Authentication', {}).get('enforce_payment', False)
                        ui.label(f"Payment Enforcement: {'Enabled' if enforce_payment else 'Disabled'}").classes("text-sm")


def create_api_keys_card(panels_grid):
    """Create API Keys Management card."""
    with panels_grid:
        with ui.card().classes("w-full").props("data-section='api_keys'"):
            ui.label("API Keys Management").classes("text-xl font-semibold mb-4")

            try:
                from api_keys_manager import APIKeysManager
                keys_manager = APIKeysManager()

                # Keys table
                keys_table = ui.table(
                    columns=[
                        {"name": "name", "label": "Name", "field": "name", "required": True},
                        {"name": "api_key", "label": "API Key", "field": "api_key"},
                        {"name": "created", "label": "Created", "field": "created"}
                    ],
                    rows=[],
                    row_key="name"
                ).classes("w-full")

                def refresh_keys_table():
                    try:
                        keys = keys_manager.get_keys()
                        display_keys = []
                        for k in keys:
                            masked_key = k.get('api_key', '')
                            if len(masked_key) > 8:
                                masked_key = masked_key[:4] + "..." + masked_key[-4:]
                            display_keys.append({
                                "name": k.get('name', ''),
                                "api_key": masked_key,
                                "created": k.get('created_at', 'N/A')
                            })
                        keys_table.rows = display_keys
                    except Exception as e:
                        logger.error(f"Error refreshing keys table: {e}")
                        ui.notify(f"Error: {str(e)}", type="negative")

                refresh_keys_table()

                # Add new key form
                with ui.card().classes("w-full p-4 mt-4"):
                    ui.label("Add New API Key").classes("text-lg font-semibold mb-2")

                    new_key_name = ui.input(label="Key Name", placeholder="e.g., Alpha Vantage Production").classes("w-full")
                    new_key_value = ui.input(label="API Key", password=True, placeholder="Enter API key").classes("w-full")

                    def add_key():
                        try:
                            if not new_key_name.value or not new_key_value.value:
                                ui.notify("Please fill in both name and key", type="warning")
                                return

                            keys_manager.add_key(new_key_name.value, new_key_value.value)
                            ui.notify(f"Added API key: {new_key_name.value}", type="positive")
                            new_key_name.value = ""
                            new_key_value.value = ""
                            refresh_keys_table()
                        except Exception as e:
                            logger.error(f"Error adding key: {e}")
                            ui.notify(f"Error: {str(e)}", type="negative")

                    ui.button("Add Key", icon="add", color="primary", on_click=add_key).classes("mt-2")

            except ImportError:
                ui.label("API Keys Manager not available. Install required dependencies.").classes("text-red-500")
            except Exception as e:
                logger.error(f"Error loading API keys manager: {e}")
                ui.label(f"Error: {str(e)}").classes("text-red-500")


def create_search_card(panels_grid):
    """Create Search card."""
    with panels_grid:
        with ui.card().classes("w-full").props("data-section='search'"):
            ui.label("Search").classes("text-xl font-semibold mb-4")

            app = get_app_instance()

            search_input = ui.input(placeholder="Search records, series, metrics...").classes("w-full")

            # Filters
            from file_exporter import FileExporter
            exporter = FileExporter()
            all_formats = exporter.get_supported_formats()
            file_type_options = ["All"] + sorted(all_formats)

            with ui.row().classes("w-full gap-2"):
                file_type_filter = ui.select(
                    file_type_options,
                    label="File Type",
                    value="All"
                ).classes("flex-1")

                series_filter = ui.input(label="Series ID", placeholder="Filter by series...").classes("flex-1")

            search_button = ui.button("Search", icon="search", color="primary")

            # Results table
            results_table = ui.table(
                columns=[
                    {"name": "key", "label": "Key", "field": "key", "required": True},
                    {"name": "type", "label": "Type", "field": "type"},
                    {"name": "size", "label": "Size", "field": "size"}
                ],
                rows=[],
                row_key="key"
            ).classes("w-full mt-4")

            results_count_label = ui.label("No results").classes("text-sm text-gray-500")

            def perform_search():
                try:
                    search_button.set_enabled(False)
                    query = search_input.value.lower() if search_input.value else ""

                    if not app.storage:
                        ui.notify("Storage not available", type="warning")
                        search_button.set_enabled(True)
                        return

                    all_keys = app.storage.list_keys()

                    filtered_keys = []
                    for key in all_keys:
                        if file_type_filter.value != "All":
                            if not key.lower().endswith(f".{file_type_filter.value.lower()}"):
                                continue

                        if query:
                            if query not in key.lower():
                                continue

                        if series_filter.value:
                            if series_filter.value.lower() not in key.lower():
                                continue

                        filtered_keys.append(key)

                    results = []
                    for key in filtered_keys[:100]:
                        file_type = key.split('.')[-1].upper() if '.' in key else 'DATA'
                        size_bytes = app.storage.get_size(key)

                        if size_bytes is not None:
                            if size_bytes >= 1024 * 1024:
                                size_str = f"{size_bytes / (1024 * 1024):.2f} MB"
                            elif size_bytes >= 1024:
                                size_str = f"{size_bytes / 1024:.2f} KB"
                            else:
                                size_str = f"{size_bytes} B"
                        else:
                            size_str = "N/A"

                        results.append({
                            "key": key,
                            "type": file_type,
                            "size": size_str
                        })

                    results_table.rows = results
                    results_count_label.text = f"Found {len(results)} result(s)"

                    if len(results) == 0:
                        ui.notify("No results found", type="info")
                    else:
                        ui.notify(f"Found {len(results)} results", type="positive")

                    search_button.set_enabled(True)
                except Exception as e:
                    logger.error(f"Error performing search: {e}", exc_info=True)
                    ui.notify(f"Search error: {str(e)}", type="negative")
                    search_button.set_enabled(True)

            search_button.on_click(perform_search)
            search_input.on('keydown.enter', perform_search)


def create_payment_card(panels_grid):
    """Create Payment & Billing card."""
    with panels_grid:
        with ui.card().classes("w-full").props("data-section='payment'"):
            ui.label("Payment & Billing").classes("text-xl font-semibold mb-4")

            app = get_app_instance()

            hours_remaining = None
            hours_used = 0.0

            if app.auth_manager and app.auth_manager.supabase_client:
                try:
                    pass  # Would get hours from Supabase
                except Exception as e:
                    logger.debug(f"Could not get payment info: {e}")

            with ui.column().classes("w-full gap-4"):
                # Current Balance
                with ui.card().classes("w-full p-4 bg-blue-50 dark:bg-blue-900"):
                    ui.label("Current Balance").classes("text-sm font-semibold mb-2")
                    if hours_remaining is not None:
                        ui.label(f"{hours_remaining:.2f} hours remaining").classes("text-2xl font-bold text-green-600")
                    else:
                        ui.label("Hours balance not available").classes("text-lg text-gray-500")
                        ui.label("Connect to Supabase and authenticate to view balance").classes("text-xs text-gray-400 mt-1")

                # Usage Information
                with ui.card().classes("w-full p-4"):
                    ui.label("Usage Information").classes("text-sm font-semibold mb-2")
                    ui.label(f"Hours Used: {hours_used:.2f}h").classes("text-sm")

                # Hour Packages
                with ui.card().classes("w-full p-4"):
                    ui.label("Purchase Hours").classes("text-sm font-semibold mb-3")
                    packages = [
                        {"hours": 5, "price": 25, "name": "5 Hours Pack"},
                        {"hours": 10, "price": 45, "name": "10 Hours Pack"},
                        {"hours": 20, "price": 80, "name": "20 Hours Pack"},
                        {"hours": 50, "price": 180, "name": "50 Hours Pack"}
                    ]

                    with ui.grid(columns=2).classes("w-full gap-2"):
                        for pkg in packages:
                            with ui.card().classes("p-3 cursor-pointer hover:bg-gray-100"):
                                ui.label(pkg["name"]).classes("font-semibold")
                                ui.label(f"{pkg['hours']} hours").classes("text-sm")
                                ui.label(f"${pkg['price']}").classes("text-lg font-bold text-blue-600")

                    ui.label("Payment integration coming soon").classes("text-xs text-gray-400 mt-2")


def create_settings_card(panels_grid):
    """Create Settings card."""
    with panels_grid:
        with ui.card().classes("w-full").props("data-section='settings'"):
            ui.label("Settings").classes("text-xl font-semibold mb-4")

            app = get_app_instance()

            # Create tabs
            with ui.tabs().classes("w-full") as tabs:
                general_tab = ui.tab("General")
                api_tab = ui.tab("API")
                display_tab = ui.tab("Display")
                performance_tab = ui.tab("Performance")

            with ui.tab_panels(tabs, value=general_tab).classes("w-full"):
                # General Settings
                with ui.tab_panel(general_tab):
                    with ui.column().classes("w-full gap-4"):
                        storage_backend_select = ui.select(
                            ["local", "s3", "wasabi", "supabase"],
                            label="Storage Backend",
                            value=app.config.get('Data', {}).get('storage_backend', 'local')
                        ).classes("w-full")

                        storage_path_input = ui.input(
                            label="Storage Path",
                            value=app.config.get('Data', {}).get('csv_dir', 'data')
                        ).classes("w-full")

                        log_level_select = ui.select(
                            ["DEBUG", "INFO", "WARNING", "ERROR"],
                            label="Log Level",
                            value=app.config.get('Logging', {}).get('level', 'INFO')
                        ).classes("w-full")

                        log_file_input = ui.input(
                            label="Log File",
                            value=app.config.get('Logging', {}).get('file', 'variosync.log')
                        ).classes("w-full")

                # API Settings
                with ui.tab_panel(api_tab):
                    with ui.column().classes("w-full gap-4"):
                        timeout_input = ui.number(
                            label="API Timeout (seconds)",
                            value=app.config.get('Download', {}).get('timeout', 30),
                            min=1,
                            max=300
                        ).classes("w-full")

                        max_retries_input = ui.number(
                            label="Max Retries",
                            value=app.config.get('Download', {}).get('max_retries', 3),
                            min=0,
                            max=10
                        ).classes("w-full")

                        rate_limit_input = ui.number(
                            label="Rate Limit Delay (seconds)",
                            value=app.config.get('Download', {}).get('rate_limit_delay', 1.0),
                            min=0.1,
                            max=60.0,
                            step=0.1
                        ).classes("w-full")

                # Display Settings
                with ui.tab_panel(display_tab):
                    with ui.column().classes("w-full gap-4"):
                        rows_per_page_input = ui.number(
                            label="Rows Per Page",
                            value=app.config.get('Display', {}).get('rows_per_page', 100),
                            min=10,
                            max=1000
                        ).classes("w-full")

                        theme_select = ui.select(
                            ["default", "dark", "light"],
                            label="Theme",
                            value=app.config.get('Display', {}).get('theme', 'default')
                        ).classes("w-full")

                        font_size_input = ui.number(
                            label="Font Size",
                            value=app.config.get('Display', {}).get('font_size', 10),
                            min=8,
                            max=20
                        ).classes("w-full")

                # Performance Settings
                with ui.tab_panel(performance_tab):
                    with ui.column().classes("w-full gap-4"):
                        cache_size_input = ui.number(
                            label="Cache Size",
                            value=app.config.get('Data', {}).get('cache_size', 1000),
                            min=100,
                            max=10000
                        ).classes("w-full")

                        thread_count_input = ui.number(
                            label="Thread Count",
                            value=app.config.get('Data', {}).get('thread_count', 4),
                            min=1,
                            max=16
                        ).classes("w-full")

                        memory_limit_input = ui.number(
                            label="Max input file size (MB)",
                            value=app.config.get('Performance', {}).get('memory_limit', 1024),
                            min=1,
                            max=8192
                        ).classes("w-full")
                        ui.label(
                            "Enforced on process/load: files larger than this are rejected."
                        ).classes("text-xs text-gray-500")

            # Save button
            def save_settings():
                try:
                    updated_config = app.config.config.copy()

                    if 'Data' not in updated_config:
                        updated_config['Data'] = {}
                    updated_config['Data']['storage_backend'] = storage_backend_select.value
                    updated_config['Data']['csv_dir'] = storage_path_input.value
                    updated_config['Data']['cache_size'] = int(cache_size_input.value)
                    updated_config['Data']['thread_count'] = int(thread_count_input.value)

                    if 'Logging' not in updated_config:
                        updated_config['Logging'] = {}
                    updated_config['Logging']['level'] = log_level_select.value
                    updated_config['Logging']['file'] = log_file_input.value

                    if 'Download' not in updated_config:
                        updated_config['Download'] = {}
                    updated_config['Download']['timeout'] = int(timeout_input.value)
                    updated_config['Download']['max_retries'] = int(max_retries_input.value)
                    updated_config['Download']['rate_limit_delay'] = float(rate_limit_input.value)

                    if 'Display' not in updated_config:
                        updated_config['Display'] = {}
                    updated_config['Display']['rows_per_page'] = int(rows_per_page_input.value)
                    updated_config['Display']['theme'] = theme_select.value
                    updated_config['Display']['font_size'] = int(font_size_input.value)

                    if 'Performance' not in updated_config:
                        updated_config['Performance'] = {}
                    updated_config['Performance']['memory_limit'] = int(memory_limit_input.value)

                    config_path = getattr(app.config, 'config_path', 'config.json')
                    with open(config_path, 'w') as f:
                        json.dump(updated_config, f, indent=2)

                    ui.notify("Settings saved successfully. Restart application to apply changes.", type="positive")
                except Exception as e:
                    logger.error(f"Error saving settings: {e}", exc_info=True)
                    ui.notify(f"Error saving settings: {str(e)}", type="negative")

            with ui.row().classes("w-full justify-between mt-4"):
                ui.button("Reset to Defaults", icon="refresh", on_click=lambda: ui.notify("Reset functionality coming soon", type="info"))
                ui.button("Save", icon="save", color="primary", on_click=save_settings)


def create_download_card(panels_grid):
    """Create Download from API card."""
    with panels_grid:
        with ui.card().classes("w-full").props("data-section='download'"):
            ui.label("Download from API").classes("text-xl font-semibold mb-2")

            app = get_app_instance()
            api_presets = get_api_presets()

            # Help text
            with ui.card().classes("w-full p-3 mb-4 bg-blue-50 border-l-4 border-blue-500"):
                ui.label("Getting Started").classes("font-semibold text-blue-800 mb-1")
                ui.label("Choose an API preset or configure a custom API. Enter your API key and entity/symbol to download data.").classes("text-sm text-blue-700")

            # API preset selector
            api_preset_select = ui.select(
                list(api_presets.keys()),
                label="API Preset",
                value="Custom API"
            ).classes("w-full")

            # Form fields
            api_name_input = ui.input(label="API Name", placeholder="e.g., Alpha Vantage").classes("w-full")
            base_url_input = ui.input(label="Base URL", placeholder="https://api.example.com").classes("w-full")
            endpoint_input = ui.input(label="Endpoint", placeholder="/data/history").classes("w-full")
            api_key_input = ui.input(label="API Key", password=True, placeholder="Your API key").classes("w-full")
            entity_input = ui.input(label="Entity/Symbol", placeholder="e.g., AAPL, NYC").classes("w-full")

            with ui.row().classes("w-full gap-2"):
                with ui.column().classes("flex-1"):
                    ui.label("Start Date").classes("text-sm mb-1")
                    start_date_input = ui.date().classes("w-full")
                with ui.column().classes("flex-1"):
                    ui.label("End Date").classes("text-sm mb-1")
                    end_date_input = ui.date().classes("w-full")

            status_label = ui.label("Ready to download").classes("text-sm mt-2")
            download_button = ui.button("Download", icon="download", color="primary").classes("mt-2")

            def apply_preset():
                preset_name = api_preset_select.value
                if preset_name != "Custom API" and preset_name in api_presets:
                    preset = api_presets[preset_name]
                    api_name_input.value = preset_name
                    base_url_input.value = preset.get("base_url", "")
                    endpoint_input.value = preset.get("endpoint", "")
                    api_key_input.value = ""
                    if preset.get("note"):
                        ui.notify(preset["note"], type="info")

            api_preset_select.on('update:modelValue', apply_preset)

            def execute_download():
                try:
                    download_button.set_enabled(False)
                    status_label.text = "Downloading..."

                    preset_name = api_preset_select.value
                    preset_config = api_presets.get(preset_name) if preset_name != "Custom API" else {}

                    api_config = {
                        "name": api_name_input.value or preset_name or "Custom API",
                        "base_url": base_url_input.value or preset_config.get("base_url", ""),
                        "endpoint": endpoint_input.value or preset_config.get("endpoint", ""),
                        "api_key": api_key_input.value,
                        "api_key_param": preset_config.get("api_key_param", "apikey"),
                        "entity_param": preset_config.get("entity_param", "symbol"),
                        "start_date_param": preset_config.get("start_date_param", "from"),
                        "end_date_param": preset_config.get("end_date_param", "to"),
                        "date_format": preset_config.get("date_format", "YYYY-MM-DD"),
                        "response_format": "json"
                    }

                    if not all([base_url_input.value, endpoint_input.value, api_key_input.value, entity_input.value]):
                        status_label.text = "Please fill in all required fields"
                        download_button.set_enabled(True)
                        return

                    from api_downloader import APIDownloader
                    from datetime import datetime as dt

                    downloader = APIDownloader(api_config, app.storage)

                    start_date = None
                    end_date = None
                    if start_date_input.value:
                        if isinstance(start_date_input.value, str):
                            start_date = dt.fromisoformat(start_date_input.value)
                        else:
                            start_date = dt.combine(start_date_input.value, dt.min.time())
                    if end_date_input.value:
                        if isinstance(end_date_input.value, str):
                            end_date = dt.fromisoformat(end_date_input.value)
                        else:
                            end_date = dt.combine(end_date_input.value, dt.max.time())

                    success = downloader.download_and_save(
                        entity_input.value,
                        start_date,
                        end_date
                    )

                    if success:
                        status_label.text = "Download completed successfully!"
                        ui.notify("Download completed", type="positive")
                    else:
                        status_label.text = "Download failed. Check API configuration."
                        ui.notify("Download failed", type="negative")

                    download_button.set_enabled(True)
                except Exception as e:
                    logger.error(f"Error downloading from API: {e}", exc_info=True)
                    status_label.text = f"Error: {str(e)}"
                    ui.notify(f"Download error: {str(e)}", type="negative")
                    download_button.set_enabled(True)

            download_button.on_click(execute_download)


def create_conversion_card(panels_grid):
    """Create Data Conversion & Transfer card for reading, writing, appending, editing and converting
    data between browser storage, S3 buckets, and databases."""
    with panels_grid:
        with ui.card().classes("w-full").props("data-section='conversion'"):
            ui.label("Data Conversion & Transfer").classes("text-xl font-semibold mb-2")

            app = get_app_instance()

            # Help text
            with ui.card().classes("w-full p-3 mb-4 bg-green-50 border-l-4 border-green-500"):
                ui.label("Multi-Storage Data Operations").classes("font-semibold text-green-800 mb-1")
                ui.label("Read, write, append, edit and convert data between Browser Storage, S3 buckets, and Databases.").classes("text-sm text-green-700")

            # Get supported formats
            from file_exporter import FileExporter
            from file_loader import FileLoader

            exporter = FileExporter()
            export_formats = sorted(exporter.get_supported_formats())

            # State management
            state = {
                "records": [],
                "cleaned": [],
                "source_storage": None,
                "dest_storage": None,
                "s3_client": None,
                "supabase_client": None,
            }

            # ============ STORAGE BACKEND HELPERS ============
            def get_storage_backend(backend_type: str, config: dict):
                """Create or get a storage backend instance."""
                import os
                if backend_type == "browser":
                    return app.storage
                elif backend_type == "s3":
                    from storage_impl import S3Storage
                    bucket = config.get("bucket") or os.getenv("AWS_BUCKET_NAME", "")
                    endpoint = config.get("endpoint") or os.getenv("AWS_ENDPOINT_URL")
                    access_key = config.get("access_key") or os.getenv("AWS_ACCESS_KEY_ID")
                    secret_key = config.get("secret_key") or os.getenv("AWS_SECRET_ACCESS_KEY")
                    if not bucket:
                        raise ValueError("S3 bucket name is required")
                    return S3Storage(bucket, endpoint, access_key, secret_key)
                elif backend_type == "database":
                    # Return supabase client wrapper for database operations
                    return get_supabase_client(config)
                return None

            def get_supabase_client(config: dict):
                """Get or create Supabase client."""
                import os
                if state["supabase_client"]:
                    return state["supabase_client"]
                try:
                    from supabase_client import SupabaseClient
                    url = config.get("url") or os.getenv("SUPABASE_URL")
                    key = config.get("key") or os.getenv("SUPABASE_KEY")
                    if url and key:
                        state["supabase_client"] = SupabaseClient(url, key)
                        return state["supabase_client"]
                except Exception as e:
                    logger.error(f"Failed to create Supabase client: {e}")
                return None

            # ============ TABS FOR OPERATIONS ============
            with ui.tabs().classes("w-full") as tabs:
                read_tab = ui.tab("Read", icon="download")
                write_tab = ui.tab("Write", icon="upload")
                append_tab = ui.tab("Append", icon="add")
                edit_tab = ui.tab("Edit", icon="edit")
                convert_tab = ui.tab("Convert", icon="swap_horiz")

            with ui.tab_panels(tabs, value=read_tab).classes("w-full"):

                # ============ READ TAB ============
                with ui.tab_panel(read_tab):
                    ui.label("Read Data from Storage").classes("font-semibold text-lg mb-2")

                    # Source backend selection
                    read_source_type = ui.select(
                        ["browser", "s3", "database"],
                        label="Source Storage",
                        value="browser"
                    ).classes("w-full")

                    # S3 config (shown when s3 selected)
                    with ui.card().classes("w-full p-3 bg-gray-50 mt-2") as read_s3_config:
                        ui.label("S3 Configuration").classes("text-sm font-semibold mb-2")
                        read_s3_bucket = ui.input(label="Bucket Name", placeholder="my-bucket").classes("w-full")
                        read_s3_endpoint = ui.input(label="Endpoint URL (optional)", placeholder="https://s3.amazonaws.com").classes("w-full")
                        read_s3_access_key = ui.input(label="Access Key (optional, uses env if empty)").classes("w-full")
                        read_s3_secret_key = ui.input(label="Secret Key (optional)", password=True).classes("w-full")

                    # Database config (shown when database selected)
                    with ui.card().classes("w-full p-3 bg-gray-50 mt-2") as read_db_config:
                        ui.label("Database Configuration").classes("text-sm font-semibold mb-2")
                        read_db_url = ui.input(label="Supabase URL", placeholder="https://xxx.supabase.co").classes("w-full")
                        read_db_key = ui.input(label="Supabase Key", password=True).classes("w-full")
                        read_db_table = ui.input(label="Table Name", value="time_series_data").classes("w-full")
                        read_db_series_id = ui.input(label="Series ID (filter)", placeholder="Leave empty for all").classes("w-full")

                    def update_read_config_visibility():
                        read_s3_config.set_visibility(read_source_type.value == "s3")
                        read_db_config.set_visibility(read_source_type.value == "database")

                    read_source_type.on('update:modelValue', update_read_config_visibility)
                    update_read_config_visibility()

                    # File selection for browser/s3
                    read_file_select = ui.select([], label="Select file", with_input=True).classes("w-full mt-2")

                    def refresh_read_files():
                        """Refresh file list based on selected source."""
                        try:
                            source_type = read_source_type.value
                            if source_type == "browser":
                                if app.storage:
                                    keys = app.storage.list_keys()
                                    read_file_select.options = sorted(keys)
                                    ui.notify(f"Found {len(keys)} files in browser storage", type="info")
                            elif source_type == "s3":
                                config = {
                                    "bucket": read_s3_bucket.value,
                                    "endpoint": read_s3_endpoint.value,
                                    "access_key": read_s3_access_key.value,
                                    "secret_key": read_s3_secret_key.value
                                }
                                storage = get_storage_backend("s3", config)
                                if storage:
                                    keys = storage.list_keys()
                                    read_file_select.options = sorted(keys)
                                    ui.notify(f"Found {len(keys)} files in S3", type="info")
                            elif source_type == "database":
                                ui.notify("For database, use Series ID filter and click Read", type="info")
                                read_file_select.options = []
                        except Exception as e:
                            logger.error(f"Error refreshing files: {e}")
                            ui.notify(f"Error: {str(e)}", type="negative")

                    ui.button("Refresh Files", icon="refresh", on_click=refresh_read_files).classes("mt-1")

                    # Preview table
                    read_preview_table = ui.table(columns=[], rows=[], row_key="__idx__").classes("w-full max-h-64 overflow-auto mt-2")
                    read_status = ui.label("No data loaded").classes("text-sm text-gray-500 mt-1")

                    def execute_read():
                        """Read data from selected source."""
                        import tempfile
                        import os as os_module
                        try:
                            source_type = read_source_type.value
                            records = []

                            if source_type == "database":
                                # Read from Supabase
                                config = {"url": read_db_url.value, "key": read_db_key.value}
                                client = get_supabase_client(config)
                                if client:
                                    series_id = read_db_series_id.value
                                    if series_id:
                                        records = client.query_time_series(series_id, limit=10000)
                                    else:
                                        # Query all data from table
                                        try:
                                            response = client.client.table(read_db_table.value or "time_series_data").select("*").limit(10000).execute()
                                            records = response.data if response.data else []
                                        except Exception as e:
                                            logger.error(f"Database query error: {e}")
                                            ui.notify(f"Database error: {str(e)}", type="negative")
                                            return
                                else:
                                    ui.notify("Could not connect to database", type="negative")
                                    return
                            else:
                                # Read from browser or S3
                                file_key = read_file_select.value
                                if not file_key:
                                    ui.notify("Please select a file", type="warning")
                                    return

                                if source_type == "browser":
                                    storage = app.storage
                                else:
                                    config = {
                                        "bucket": read_s3_bucket.value,
                                        "endpoint": read_s3_endpoint.value,
                                        "access_key": read_s3_access_key.value,
                                        "secret_key": read_s3_secret_key.value
                                    }
                                    storage = get_storage_backend("s3", config)

                                if not storage:
                                    ui.notify("Storage not available", type="negative")
                                    return

                                content = storage.load(file_key)
                                if content is None:
                                    ui.notify("Could not read file", type="negative")
                                    return

                                # Write to temp file and load
                                ext = Path(file_key).suffix or ".json"
                                with tempfile.NamedTemporaryFile(mode='wb', suffix=ext, delete=False) as tmp:
                                    tmp_path = tmp.name
                                    if isinstance(content, str):
                                        content = content.encode('utf-8')
                                    tmp.write(content)

                                records = FileLoader.load(tmp_path)
                                os_module.unlink(tmp_path)

                            if not records:
                                ui.notify("No records found", type="warning")
                                read_status.text = "No records found"
                                return

                            state["records"] = records
                            state["cleaned"] = records.copy()

                            # Update preview
                            preview = records[:50]
                            for i, rec in enumerate(preview):
                                rec["__idx__"] = i

                            if preview:
                                cols = [{"name": k, "label": k, "field": k} for k in preview[0].keys() if k != "__idx__"]
                                read_preview_table.columns = cols[:12]
                                read_preview_table.rows = preview

                            read_status.text = f"Loaded {len(records)} records (showing first 50)"
                            ui.notify(f"Loaded {len(records)} records", type="positive")

                        except Exception as e:
                            logger.error(f"Read error: {e}", exc_info=True)
                            ui.notify(f"Error: {str(e)}", type="negative")

                    ui.button("Read Data", icon="download", color="primary", on_click=execute_read).classes("mt-2 w-full")

                # ============ WRITE TAB ============
                with ui.tab_panel(write_tab):
                    ui.label("Write Data to Storage").classes("font-semibold text-lg mb-2")
                    ui.label("Write the currently loaded data to a destination.").classes("text-sm text-gray-600 mb-2")

                    # Destination backend selection
                    write_dest_type = ui.select(
                        ["browser", "s3", "database"],
                        label="Destination Storage",
                        value="browser"
                    ).classes("w-full")

                    # S3 config
                    with ui.card().classes("w-full p-3 bg-gray-50 mt-2") as write_s3_config:
                        ui.label("S3 Configuration").classes("text-sm font-semibold mb-2")
                        write_s3_bucket = ui.input(label="Bucket Name", placeholder="my-bucket").classes("w-full")
                        write_s3_endpoint = ui.input(label="Endpoint URL (optional)").classes("w-full")
                        write_s3_access_key = ui.input(label="Access Key (optional)").classes("w-full")
                        write_s3_secret_key = ui.input(label="Secret Key (optional)", password=True).classes("w-full")

                    # Database config
                    with ui.card().classes("w-full p-3 bg-gray-50 mt-2") as write_db_config:
                        ui.label("Database Configuration").classes("text-sm font-semibold mb-2")
                        write_db_url = ui.input(label="Supabase URL").classes("w-full")
                        write_db_key = ui.input(label="Supabase Key", password=True).classes("w-full")
                        write_db_table = ui.input(label="Table Name", value="time_series_data").classes("w-full")

                    def update_write_config_visibility():
                        write_s3_config.set_visibility(write_dest_type.value == "s3")
                        write_db_config.set_visibility(write_dest_type.value == "database")

                    write_dest_type.on('update:modelValue', update_write_config_visibility)
                    update_write_config_visibility()

                    # Output settings
                    write_filename = ui.input(label="Output filename", placeholder="output_data").classes("w-full mt-2")
                    write_format = ui.select(export_formats, label="Output format", value="json").classes("w-full")

                    write_status = ui.label("Load data first using the Read tab").classes("text-sm text-gray-500 mt-2")

                    def execute_write():
                        """Write data to selected destination."""
                        import tempfile
                        import os as os_module
                        try:
                            if not state["cleaned"]:
                                ui.notify("No data to write. Use Read tab first.", type="warning")
                                return

                            dest_type = write_dest_type.value
                            out_format = write_format.value
                            format_info = exporter.get_format_info(out_format)
                            ext = format_info.get("ext", f".{out_format}") if format_info else f".{out_format}"

                            filename = write_filename.value or "output_data"
                            if not filename.endswith(ext):
                                filename += ext

                            if dest_type == "database":
                                # Write to Supabase
                                config = {"url": write_db_url.value, "key": write_db_key.value}
                                client = get_supabase_client(config)
                                if client:
                                    table = write_db_table.value or "time_series_data"
                                    try:
                                        # Insert records in batches
                                        records = state["cleaned"]
                                        batch_size = 100
                                        for i in range(0, len(records), batch_size):
                                            batch = records[i:i + batch_size]
                                            client.client.table(table).insert(batch).execute()
                                        ui.notify(f"Wrote {len(records)} records to {table}", type="positive")
                                        write_status.text = f"Wrote {len(records)} records to database"
                                    except Exception as e:
                                        logger.error(f"Database write error: {e}")
                                        ui.notify(f"Database error: {str(e)}", type="negative")
                                else:
                                    ui.notify("Could not connect to database", type="negative")
                            else:
                                # Write to file storage (browser or S3)
                                with tempfile.NamedTemporaryFile(mode='wb', suffix=ext, delete=False) as tmp:
                                    tmp_path = tmp.name

                                success = exporter.export(state["cleaned"], tmp_path, out_format)
                                if not success:
                                    os_module.unlink(tmp_path)
                                    ui.notify("Export failed", type="negative")
                                    return

                                with open(tmp_path, 'rb') as f:
                                    content = f.read()
                                os_module.unlink(tmp_path)

                                if dest_type == "browser":
                                    storage = app.storage
                                else:
                                    config = {
                                        "bucket": write_s3_bucket.value,
                                        "endpoint": write_s3_endpoint.value,
                                        "access_key": write_s3_access_key.value,
                                        "secret_key": write_s3_secret_key.value
                                    }
                                    storage = get_storage_backend("s3", config)

                                if storage:
                                    storage.save(filename, content)
                                    ui.notify(f"Saved {filename} ({len(state['cleaned'])} records)", type="positive")
                                    write_status.text = f"Wrote {filename} successfully"
                                else:
                                    ui.notify("Storage not available", type="negative")

                        except Exception as e:
                            logger.error(f"Write error: {e}", exc_info=True)
                            ui.notify(f"Error: {str(e)}", type="negative")

                    ui.button("Write Data", icon="upload", color="primary", on_click=execute_write).classes("mt-2 w-full")

                # ============ APPEND TAB ============
                with ui.tab_panel(append_tab):
                    ui.label("Append Data to Existing File").classes("font-semibold text-lg mb-2")
                    ui.label("Append the currently loaded data to an existing file or database table.").classes("text-sm text-gray-600 mb-2")

                    append_dest_type = ui.select(
                        ["browser", "s3", "database"],
                        label="Destination Storage",
                        value="browser"
                    ).classes("w-full")

                    # S3 config
                    with ui.card().classes("w-full p-3 bg-gray-50 mt-2") as append_s3_config:
                        ui.label("S3 Configuration").classes("text-sm font-semibold mb-2")
                        append_s3_bucket = ui.input(label="Bucket Name").classes("w-full")
                        append_s3_endpoint = ui.input(label="Endpoint URL (optional)").classes("w-full")
                        append_s3_access_key = ui.input(label="Access Key (optional)").classes("w-full")
                        append_s3_secret_key = ui.input(label="Secret Key (optional)", password=True).classes("w-full")

                    # Database config
                    with ui.card().classes("w-full p-3 bg-gray-50 mt-2") as append_db_config:
                        ui.label("Database Configuration").classes("text-sm font-semibold mb-2")
                        append_db_url = ui.input(label="Supabase URL").classes("w-full")
                        append_db_key = ui.input(label="Supabase Key", password=True).classes("w-full")
                        append_db_table = ui.input(label="Table Name", value="time_series_data").classes("w-full")

                    def update_append_config_visibility():
                        append_s3_config.set_visibility(append_dest_type.value == "s3")
                        append_db_config.set_visibility(append_dest_type.value == "database")

                    append_dest_type.on('update:modelValue', update_append_config_visibility)
                    update_append_config_visibility()

                    append_file_select = ui.select([], label="Select file to append to", with_input=True).classes("w-full mt-2")

                    def refresh_append_files():
                        try:
                            dest_type = append_dest_type.value
                            if dest_type == "browser":
                                if app.storage:
                                    keys = app.storage.list_keys()
                                    append_file_select.options = sorted(keys)
                            elif dest_type == "s3":
                                config = {
                                    "bucket": append_s3_bucket.value,
                                    "endpoint": append_s3_endpoint.value,
                                    "access_key": append_s3_access_key.value,
                                    "secret_key": append_s3_secret_key.value
                                }
                                storage = get_storage_backend("s3", config)
                                if storage:
                                    keys = storage.list_keys()
                                    append_file_select.options = sorted(keys)
                            elif dest_type == "database":
                                ui.notify("For database append, records will be inserted into the specified table", type="info")
                        except Exception as e:
                            logger.error(f"Error refreshing append files: {e}")
                            ui.notify(f"Error: {str(e)}", type="negative")

                    ui.button("Refresh Files", icon="refresh", on_click=refresh_append_files).classes("mt-1")

                    append_status = ui.label("Load data first, then select destination").classes("text-sm text-gray-500 mt-2")

                    def execute_append():
                        """Append data to existing file or database."""
                        import tempfile
                        import os as os_module
                        try:
                            if not state["cleaned"]:
                                ui.notify("No data to append. Use Read tab first.", type="warning")
                                return

                            dest_type = append_dest_type.value

                            if dest_type == "database":
                                # Append to database (same as write, just inserts)
                                config = {"url": append_db_url.value, "key": append_db_key.value}
                                client = get_supabase_client(config)
                                if client:
                                    table = append_db_table.value or "time_series_data"
                                    records = state["cleaned"]
                                    batch_size = 100
                                    for i in range(0, len(records), batch_size):
                                        batch = records[i:i + batch_size]
                                        client.client.table(table).insert(batch).execute()
                                    ui.notify(f"Appended {len(records)} records to {table}", type="positive")
                                    append_status.text = f"Appended {len(records)} records"
                                else:
                                    ui.notify("Could not connect to database", type="negative")
                            else:
                                # Append to file
                                file_key = append_file_select.value
                                if not file_key:
                                    ui.notify("Please select a file to append to", type="warning")
                                    return

                                if dest_type == "browser":
                                    storage = app.storage
                                else:
                                    config = {
                                        "bucket": append_s3_bucket.value,
                                        "endpoint": append_s3_endpoint.value,
                                        "access_key": append_s3_access_key.value,
                                        "secret_key": append_s3_secret_key.value
                                    }
                                    storage = get_storage_backend("s3", config)

                                if not storage:
                                    ui.notify("Storage not available", type="negative")
                                    return

                                # Load existing file
                                existing_content = storage.load(file_key)
                                if existing_content is None:
                                    ui.notify("Could not read existing file", type="negative")
                                    return

                                ext = Path(file_key).suffix or ".json"
                                with tempfile.NamedTemporaryFile(mode='wb', suffix=ext, delete=False) as tmp:
                                    tmp_path = tmp.name
                                    if isinstance(existing_content, str):
                                        existing_content = existing_content.encode('utf-8')
                                    tmp.write(existing_content)

                                existing_records = FileLoader.load(tmp_path)
                                os_module.unlink(tmp_path)

                                # Combine records
                                combined = existing_records + state["cleaned"]

                                # Detect format and export
                                file_format = FileLoader.detect_format(file_key) or "json"
                                with tempfile.NamedTemporaryFile(mode='wb', suffix=ext, delete=False) as tmp:
                                    tmp_path = tmp.name

                                exporter.export(combined, tmp_path, file_format)

                                with open(tmp_path, 'rb') as f:
                                    new_content = f.read()
                                os_module.unlink(tmp_path)

                                storage.save(file_key, new_content)
                                ui.notify(f"Appended {len(state['cleaned'])} records to {file_key} (total: {len(combined)})", type="positive")
                                append_status.text = f"Appended to {file_key}, total: {len(combined)} records"

                        except Exception as e:
                            logger.error(f"Append error: {e}", exc_info=True)
                            ui.notify(f"Error: {str(e)}", type="negative")

                    ui.button("Append Data", icon="add", color="primary", on_click=execute_append).classes("mt-2 w-full")

                # ============ EDIT TAB ============
                with ui.tab_panel(edit_tab):
                    ui.label("Edit & Clean Data").classes("font-semibold text-lg mb-2")
                    ui.label("Apply transformations to the currently loaded data.").classes("text-sm text-gray-600 mb-2")

                    with ui.card().classes("w-full p-3 bg-gray-50"):
                        ui.label("Data Cleaning Options").classes("text-sm font-semibold mb-2")
                        with ui.column().classes("w-full gap-2"):
                            edit_remove_nulls = ui.checkbox("Remove rows with null/empty values", value=False)
                            edit_remove_duplicates = ui.checkbox("Remove duplicate rows", value=False)
                            edit_sort_by_timestamp = ui.checkbox("Sort by timestamp", value=True)
                            edit_fill_missing = ui.checkbox("Fill missing values (interpolate)", value=False)
                            edit_trim_whitespace = ui.checkbox("Trim whitespace from strings", value=True)

                            with ui.row().classes("w-full gap-2 items-center"):
                                ui.label("Timestamp column:").classes("text-sm")
                                edit_timestamp_col = ui.input(value="timestamp", placeholder="timestamp").classes("flex-1")

                    with ui.card().classes("w-full p-3 bg-gray-50 mt-2"):
                        ui.label("Column Mapping (rename columns)").classes("text-sm font-semibold mb-2")
                        ui.label("Format: old_name=new_name (one per line)").classes("text-xs text-gray-500")
                        edit_column_mapping = ui.textarea(placeholder="date=timestamp\nvalue=measurement").classes("w-full").props("rows=3")

                    with ui.card().classes("w-full p-3 bg-gray-50 mt-2"):
                        ui.label("Filter Rows").classes("text-sm font-semibold mb-2")
                        ui.label("Keep only rows matching condition (Python expression)").classes("text-xs text-gray-500")
                        edit_filter_expr = ui.input(placeholder="e.g., value > 0 and status == 'active'").classes("w-full")

                    with ui.card().classes("w-full p-3 bg-gray-50 mt-2"):
                        ui.label("Select Columns").classes("text-sm font-semibold mb-2")
                        ui.label("Comma-separated list of columns to keep (empty = all)").classes("text-xs text-gray-500")
                        edit_select_cols = ui.input(placeholder="timestamp, value, series_id").classes("w-full")

                    edit_preview_table = ui.table(columns=[], rows=[], row_key="__idx__").classes("w-full max-h-48 overflow-auto mt-2")
                    edit_status = ui.label("Load data first, then apply transformations").classes("text-sm text-gray-500 mt-1")

                    def apply_edits():
                        """Apply edit/cleaning transformations to loaded data."""
                        try:
                            import pandas as pd

                            if not state["records"]:
                                ui.notify("No data to edit. Use Read tab first.", type="warning")
                                return

                            df = pd.DataFrame(state["records"])
                            original_count = len(df)

                            # Apply column mapping
                            if edit_column_mapping.value:
                                mapping = {}
                                for line in edit_column_mapping.value.strip().split('\n'):
                                    if '=' in line:
                                        old, new = line.split('=', 1)
                                        mapping[old.strip()] = new.strip()
                                if mapping:
                                    df = df.rename(columns=mapping)

                            # Select columns
                            if edit_select_cols.value:
                                cols = [c.strip() for c in edit_select_cols.value.split(',') if c.strip()]
                                existing_cols = [c for c in cols if c in df.columns]
                                if existing_cols:
                                    df = df[existing_cols]

                            # Trim whitespace
                            if edit_trim_whitespace.value:
                                for col in df.select_dtypes(include=['object']).columns:
                                    df[col] = df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)

                            # Remove nulls
                            if edit_remove_nulls.value:
                                df = df.dropna()

                            # Remove duplicates
                            if edit_remove_duplicates.value:
                                df = df.drop_duplicates()

                            # Sort by timestamp
                            ts_col = edit_timestamp_col.value
                            if edit_sort_by_timestamp.value and ts_col in df.columns:
                                try:
                                    df[ts_col] = pd.to_datetime(df[ts_col], errors='coerce')
                                    df = df.sort_values(ts_col)
                                except Exception:
                                    pass

                            # Fill missing
                            if edit_fill_missing.value:
                                df = df.interpolate()

                            # Apply filter
                            if edit_filter_expr.value:
                                try:
                                    df = df.query(edit_filter_expr.value)
                                except Exception as e:
                                    ui.notify(f"Filter error: {e}", type="warning")

                            # Store cleaned data
                            state["cleaned"] = df.to_dict('records')

                            # Update preview
                            preview = state["cleaned"][:50]
                            for i, rec in enumerate(preview):
                                rec["__idx__"] = i

                            if preview:
                                cols = [{"name": k, "label": k, "field": k} for k in preview[0].keys() if k != "__idx__"]
                                edit_preview_table.columns = cols[:12]
                                edit_preview_table.rows = preview

                            cleaned_count = len(state["cleaned"])
                            edit_status.text = f"Original: {original_count} rows, After edit: {cleaned_count} rows"
                            ui.notify(f"Applied transformations: {original_count} -> {cleaned_count} rows", type="positive")

                        except Exception as e:
                            logger.error(f"Edit error: {e}", exc_info=True)
                            ui.notify(f"Error: {str(e)}", type="negative")

                    def reset_edits():
                        """Reset to original loaded data."""
                        if state["records"]:
                            state["cleaned"] = state["records"].copy()
                            ui.notify("Reset to original data", type="info")
                            apply_edits()

                    with ui.row().classes("w-full gap-2 mt-2"):
                        ui.button("Apply Transformations", icon="auto_fix_high", color="primary", on_click=apply_edits)
                        ui.button("Reset", icon="refresh", on_click=reset_edits)

                # ============ CONVERT TAB ============
                with ui.tab_panel(convert_tab):
                    ui.label("Convert Between Storages").classes("font-semibold text-lg mb-2")
                    ui.label("Convert and transfer data from one storage to another with format conversion.").classes("text-sm text-gray-600 mb-2")

                    with ui.row().classes("w-full gap-4"):
                        with ui.column().classes("flex-1"):
                            ui.label("Source").classes("font-semibold")
                            conv_source_type = ui.select(["browser", "s3", "database"], label="From", value="browser").classes("w-full")

                            with ui.card().classes("w-full p-2 bg-gray-50") as conv_source_s3:
                                conv_src_s3_bucket = ui.input(label="Bucket").classes("w-full")
                                conv_src_s3_endpoint = ui.input(label="Endpoint").classes("w-full")

                            with ui.card().classes("w-full p-2 bg-gray-50") as conv_source_db:
                                conv_src_db_url = ui.input(label="URL").classes("w-full")
                                conv_src_db_key = ui.input(label="Key", password=True).classes("w-full")
                                conv_src_db_table = ui.input(label="Table", value="time_series_data").classes("w-full")

                            conv_source_file = ui.select([], label="Source file", with_input=True).classes("w-full")

                        with ui.column().classes("flex-1"):
                            ui.label("Destination").classes("font-semibold")
                            conv_dest_type = ui.select(["browser", "s3", "database"], label="To", value="s3").classes("w-full")

                            with ui.card().classes("w-full p-2 bg-gray-50") as conv_dest_s3:
                                conv_dst_s3_bucket = ui.input(label="Bucket").classes("w-full")
                                conv_dst_s3_endpoint = ui.input(label="Endpoint").classes("w-full")

                            with ui.card().classes("w-full p-2 bg-gray-50") as conv_dest_db:
                                conv_dst_db_url = ui.input(label="URL").classes("w-full")
                                conv_dst_db_key = ui.input(label="Key", password=True).classes("w-full")
                                conv_dst_db_table = ui.input(label="Table", value="time_series_data").classes("w-full")

                            conv_dest_filename = ui.input(label="Destination filename").classes("w-full")

                    conv_output_format = ui.select(export_formats, label="Output Format", value="json").classes("w-full mt-2")

                    def update_conv_visibility():
                        conv_source_s3.set_visibility(conv_source_type.value == "s3")
                        conv_source_db.set_visibility(conv_source_type.value == "database")
                        conv_dest_s3.set_visibility(conv_dest_type.value == "s3")
                        conv_dest_db.set_visibility(conv_dest_type.value == "database")

                    conv_source_type.on('update:modelValue', update_conv_visibility)
                    conv_dest_type.on('update:modelValue', update_conv_visibility)
                    update_conv_visibility()

                    def refresh_conv_source():
                        try:
                            if conv_source_type.value == "browser":
                                if app.storage:
                                    conv_source_file.options = sorted(app.storage.list_keys())
                            elif conv_source_type.value == "s3":
                                config = {"bucket": conv_src_s3_bucket.value, "endpoint": conv_src_s3_endpoint.value}
                                storage = get_storage_backend("s3", config)
                                if storage:
                                    conv_source_file.options = sorted(storage.list_keys())
                        except Exception as e:
                            ui.notify(f"Error: {str(e)}", type="negative")

                    ui.button("Refresh Source Files", icon="refresh", on_click=refresh_conv_source).classes("mt-1")

                    conv_status = ui.label("Ready to convert").classes("text-sm text-gray-500 mt-2")

                    def execute_convert():
                        """Execute full conversion from source to destination."""
                        import tempfile
                        import os as os_module
                        try:
                            conv_status.text = "Converting..."

                            # 1. Read from source
                            source_type = conv_source_type.value
                            records = []

                            if source_type == "database":
                                config = {"url": conv_src_db_url.value, "key": conv_src_db_key.value}
                                client = get_supabase_client(config)
                                if client:
                                    table = conv_src_db_table.value or "time_series_data"
                                    response = client.client.table(table).select("*").limit(10000).execute()
                                    records = response.data if response.data else []
                            else:
                                file_key = conv_source_file.value
                                if not file_key:
                                    ui.notify("Please select a source file", type="warning")
                                    return

                                if source_type == "browser":
                                    storage = app.storage
                                else:
                                    config = {"bucket": conv_src_s3_bucket.value, "endpoint": conv_src_s3_endpoint.value}
                                    storage = get_storage_backend("s3", config)

                                content = storage.load(file_key) if storage else None
                                if content is None:
                                    ui.notify("Could not read source file", type="negative")
                                    return

                                ext = Path(file_key).suffix or ".json"
                                with tempfile.NamedTemporaryFile(mode='wb', suffix=ext, delete=False) as tmp:
                                    tmp_path = tmp.name
                                    if isinstance(content, str):
                                        content = content.encode('utf-8')
                                    tmp.write(content)
                                records = FileLoader.load(tmp_path)
                                os_module.unlink(tmp_path)

                            if not records:
                                ui.notify("No records found in source", type="warning")
                                return

                            # 2. Write to destination
                            dest_type = conv_dest_type.value
                            out_format = conv_output_format.value
                            format_info = exporter.get_format_info(out_format)
                            ext = format_info.get("ext", f".{out_format}") if format_info else f".{out_format}"

                            if dest_type == "database":
                                config = {"url": conv_dst_db_url.value, "key": conv_dst_db_key.value}
                                client = get_supabase_client(config)
                                if client:
                                    table = conv_dst_db_table.value or "time_series_data"
                                    batch_size = 100
                                    for i in range(0, len(records), batch_size):
                                        batch = records[i:i + batch_size]
                                        client.client.table(table).insert(batch).execute()
                                    conv_status.text = f"Converted {len(records)} records to database"
                                    ui.notify(f"Converted {len(records)} records to {table}", type="positive")
                            else:
                                filename = conv_dest_filename.value or "converted_data"
                                if not filename.endswith(ext):
                                    filename += ext

                                with tempfile.NamedTemporaryFile(mode='wb', suffix=ext, delete=False) as tmp:
                                    tmp_path = tmp.name
                                exporter.export(records, tmp_path, out_format)

                                with open(tmp_path, 'rb') as f:
                                    content = f.read()
                                os_module.unlink(tmp_path)

                                if dest_type == "browser":
                                    storage = app.storage
                                else:
                                    config = {"bucket": conv_dst_s3_bucket.value, "endpoint": conv_dst_s3_endpoint.value}
                                    storage = get_storage_backend("s3", config)

                                if storage:
                                    storage.save(filename, content)
                                    conv_status.text = f"Converted and saved: {filename}"
                                    ui.notify(f"Converted {len(records)} records to {filename}", type="positive")

                        except Exception as e:
                            logger.error(f"Convert error: {e}", exc_info=True)
                            conv_status.text = f"Error: {str(e)}"
                            ui.notify(f"Error: {str(e)}", type="negative")

                    ui.button("Convert & Transfer", icon="swap_horiz", color="primary", on_click=execute_convert).classes("mt-2 w-full")
