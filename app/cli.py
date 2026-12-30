"""
VARIOSYNC Command Line Interface
"""
import argparse
import sys
from pathlib import Path

from logger import get_logger
from .core import VariosyncApp

logger = get_logger()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="VARIOSYNC Time-Series Data Processing System")
    parser.add_argument(
        "--config",
        type=str,
        default="config.json",
        help="Path to configuration file"
    )
    parser.add_argument(
        "--process-file",
        type=str,
        help="Process a data file through validation/storage"
    )
    parser.add_argument(
        "--convert",
        nargs=2,
        metavar=("SOURCE", "DEST"),
        help="Convert SOURCE file to DEST using FormatConverter (format from extensions or overrides)"
    )
    parser.add_argument(
        "--input-format",
        type=str,
        help="Input format override for --convert / --process-file"
    )
    parser.add_argument(
        "--output-format",
        type=str,
        help="Output format override for --convert (otherwise taken from DEST extension)"
    )
    parser.add_argument(
        "--record-type",
        type=str,
        default="time_series",
        choices=["time_series", "financial"],
        help="Type of records in file"
    )
    parser.add_argument(
        "--file-format",
        type=str,
        help="Alias for --input-format (process-file). Auto-detected if not specified."
    )
    parser.add_argument(
        "--license-key",
        type=str,
        help="License key for authentication (auth runs only when this flag is set)"
    )
    parser.add_argument(
        "--required-hours",
        type=float,
        default=0.0,
        help="Required hours for operation when --license-key is set"
    )
    
    args = parser.parse_args()
    input_format = args.input_format or args.file_format

    if not args.process_file and not args.convert:
        parser.print_help()
        sys.exit(0)
    
    # Initialize application (loads config / storage for process-file)
    app = VariosyncApp(args.config)
    
    # Authenticate only when license key provided
    user_id = None
    if args.license_key:
        user_id = app.authenticate_user(args.license_key, args.required_hours)
        if not user_id:
            logger.error("Authentication failed, exiting")
            sys.exit(1)

    if args.convert:
        from format_converter import FormatConverter

        source, dest = args.convert
        if not Path(source).exists():
            logger.error(f"Source file not found: {source}")
            sys.exit(1)
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        perf = app.config.get("Performance", {}) or {}
        success = FormatConverter.convert(
            source,
            dest,
            input_format=input_format,
            output_format=args.output_format,
            max_file_size_mb=perf.get("memory_limit"),
        )
        if not success:
            detail = getattr(FormatConverter, "last_error", None) or "Conversion failed"
            logger.error(detail)
            sys.exit(1)
        logger.info(f"Converted {source} -> {dest}")
    
    # Process file if provided
    if args.process_file:
        success = app.process_data_file(args.process_file, args.record_type, input_format)
        if not success:
            detail = getattr(app, "last_error", None) or "Failed to process file"
            logger.error(detail)
            sys.exit(1)
        
        # Consume hours if authenticated
        if user_id:
            hours_consumed = 0.1
            app.auth_manager.consume_hours(user_id, hours_consumed)
            logger.info(f"Consumed {hours_consumed} hours for user {user_id}")
    
    logger.info("VARIOSYNC application completed successfully")


if __name__ == "__main__":
    main()
