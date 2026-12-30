"""
VARIOSYNC Configuration Module
Handles configuration loading, validation, and management.
"""
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from config_validator import ConfigValidator
from logger import get_logger

logger = get_logger()


class Config:
    """Main configuration manager for VARIOSYNC."""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize configuration.
        
        Args:
            config_path: Path to configuration JSON file
        """
        self.config_path = config_path or os.getenv("VARIOSYNC_CONFIG", "config.json")
        self.config: Dict[str, Any] = {}
        self.validator = ConfigValidator()
        self._load_config()
    
    def _load_config(self) -> None:
        """Load configuration from file or environment."""
        config_file = Path(self.config_path)
        
        if config_file.exists():
            try:
                with open(config_file, "r") as f:
                    self.config = json.load(f)
                logger.info(f"Loaded configuration from {self.config_path}")
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON in config file: {e}")
                self.config = {}
            except Exception as e:
                logger.error(f"Error loading config file: {e}")
                self.config = {}
        else:
            logger.warning(f"Config file not found: {self.config_path}, using defaults")
            self.config = self._get_default_config()
        
        # Override with environment variables
        self._load_from_env()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "Data": {
                "db_path": "variosync_data.duckdb",
                "csv_dir": "data",
                "cache_size": 1000,
                "thread_count": 4,
                "storage_backend": "local",
                "storage_bucket": None,
                "storage_endpoint": None,
                "export_all_file_limit": 5000,
            },
            "Display": {
                "rows_per_page": 100,
                "theme": "default",
                "font_size": 10
            },
            "Download": {
                "timeout": 30,
                "max_retries": 3,
                "rate_limit_delay": 1.0,
                "batch_size": 50
            },
            "Logging": {
                "level": "INFO",
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                "file": "variosync.log"
            },
            "Performance": {
                "memory_limit": 1024
            }
        }
    
    def _load_from_env(self) -> None:
        """Load configuration from environment variables."""
        # Supabase config
        if os.getenv("SUPABASE_URL"):
            if "Supabase" not in self.config:
                self.config["Supabase"] = {}
            self.config["Supabase"]["url"] = os.getenv("SUPABASE_URL")
        
        if os.getenv("SUPABASE_KEY"):
            if "Supabase" not in self.config:
                self.config["Supabase"] = {}
            self.config["Supabase"]["key"] = os.getenv("SUPABASE_KEY")
        
        # Storage config
        if "Data" not in self.config:
            self.config["Data"] = {}
        if os.getenv("AWS_BUCKET_NAME"):
            self.config["Data"]["storage_bucket"] = os.getenv("AWS_BUCKET_NAME")
        if os.getenv("AWS_ENDPOINT_URL"):
            self.config["Data"]["storage_endpoint"] = os.getenv("AWS_ENDPOINT_URL")
        if os.getenv("DATA_STORAGE_BACKEND"):
            self.config["Data"]["storage_backend"] = os.getenv("DATA_STORAGE_BACKEND")
        if os.getenv("VARIOSYNC_EXPORT_ALL_LIMIT"):
            try:
                self.config["Data"]["export_all_file_limit"] = int(
                    os.getenv("VARIOSYNC_EXPORT_ALL_LIMIT")
                )
            except ValueError:
                logger.warning("Invalid VARIOSYNC_EXPORT_ALL_LIMIT; ignoring")
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value.
        
        Args:
            key: Configuration key (supports dot notation)
            default: Default value if key not found
            
        Returns:
            Configuration value
        """
        keys = key.split(".")
        value = self.config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def validate(self) -> tuple[bool, Optional[str]]:
        """
        Validate current configuration.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        data = self.config.get("Data", {})
        backend = data.get("storage_backend", "local")
        if backend not in ("local", "s3", "wasabi"):
            return False, f"Unsupported storage_backend: {backend} (use local, s3, or wasabi)"

        # Validate Supabase config if present and non-placeholder
        if "Supabase" in self.config:
            supabase = self.config["Supabase"]
            url = supabase.get("url")
            key = supabase.get("key")
            # Skip strict validation for empty/placeholder local configs
            if url and key and "your-project" not in str(url) and "your-anon" not in str(key):
                is_valid, error = self.validator.validate_supabase_config(supabase)
                if not is_valid:
                    return False, f"Invalid Supabase config: {error}"
            elif supabase.get("require_supabase"):
                is_valid, error = self.validator.validate_supabase_config(supabase)
                if not is_valid:
                    return False, f"Invalid Supabase config: {error}"

        # Optional JSON Schema validation when schema file is present
        schema_path = Path(__file__).resolve().parent / "config.schema.json"
        if schema_path.exists():
            try:
                import jsonschema
                with open(schema_path, "r", encoding="utf-8") as f:
                    schema = json.load(f)
                jsonschema.validate(instance=self.config, schema=schema)
            except ImportError:
                logger.debug("jsonschema not installed; skipping schema validation")
            except Exception as e:
                return False, f"Config failed schema validation: {e}"
        
        return True, None
