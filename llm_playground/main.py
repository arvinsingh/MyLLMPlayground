"""Main entry point for the LLM playground API."""

import logging
import sys
from pathlib import Path
from typing import Optional

import uvicorn
import yaml

from .api.app import create_app
from .config.settings import AppSettings, load_config_from_file
from .utils.logging import setup_logging, setup_uvicorn_logging

logger = logging.getLogger(__name__)


def load_settings(config_path: Optional[Path] = None) -> AppSettings:
    """Load application settings from configuration file.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Application settings
    """
    if config_path is None:
        config_path = Path("config.yaml")
    
    if not config_path.exists():
        logger.error(f"Configuration file not found: {config_path}")
        logger.info("Please create a config.yaml file. See config.example.yaml for reference.")
        sys.exit(1)
    
    try:
        settings = load_config_from_file(config_path)
        logger.info(f"Loaded configuration from {config_path}")
        return settings
    except Exception as e:
        logger.error(f"Failed to load configuration: {e}")
        sys.exit(1)


def main(config_path: Optional[Path] = None):
    """Main entry point for the application.
    
    Args:
        config_path: Optional path to configuration file
    """
    settings = load_settings(config_path)
    
    log_file = None
    access_log_file = None
    
    if settings.logging.enable_file:
        logs_dir = Path(settings.logging.logs_directory)
        logs_dir.mkdir(parents=True, exist_ok=True)
        log_file = logs_dir / "llm_playground.log"
        if settings.logging.enable_access_logs:
            access_log_file = logs_dir / "access.log"
    
    setup_logging(
        log_level=settings.logging.level,
        log_file=log_file,
        max_bytes=settings.logging.max_file_size_mb * 1024 * 1024,
        backup_count=settings.logging.backup_count,
        enable_console=settings.logging.enable_console,
        json_format=settings.logging.json_format,
    )
    
    uvicorn_log_config = None
    if settings.logging.enable_file:
        uvicorn_log_config = setup_uvicorn_logging(
            log_file=log_file,
            access_log_file=access_log_file,
            max_bytes=settings.logging.max_file_size_mb * 1024 * 1024,
            backup_count=settings.logging.backup_count,
        )
    
    app = create_app(settings)
    
    logger.info(f"Starting server on {settings.host}:{settings.port}")
    logger.info(f"Logging configuration:")
    logger.info(f"  Level: {settings.logging.level}")
    logger.info(f"  Console: {settings.logging.enable_console}")
    logger.info(f"  File: {settings.logging.enable_file}")
    if settings.logging.enable_file:
        logger.info(f"  Log directory: {settings.logging.logs_directory}")
        logger.info(f"  JSON format: {settings.logging.json_format}")
    
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
        log_config=uvicorn_log_config,
        access_log=settings.logging.enable_access_logs,
    )


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="LLM Playground API")
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to configuration file (default: config.yaml)"
    )
    
    args = parser.parse_args()
    main(args.config)
