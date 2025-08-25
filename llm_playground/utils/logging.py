"""Production-ready logging configuration."""

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import Optional


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[Path] = None,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5,
    enable_console: bool = True,
    json_format: bool = False,
) -> None:
    """Set up production-ready logging configuration.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path to log file (if None, only console logging)
        max_bytes: Maximum size of log file before rotation
        backup_count: Number of backup files to keep
        enable_console: Whether to enable console logging
        json_format: Whether to use JSON format for structured logging
    """
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    
    log_level_obj = getattr(logging, log_level.upper(), logging.INFO)
    root_logger.setLevel(log_level_obj)
    
    if json_format:
        import json
        import datetime
        
        class JSONFormatter(logging.Formatter):
            def format(self, record):
                log_entry = {
                    "timestamp": datetime.datetime.fromtimestamp(record.created).isoformat(),
                    "level": record.levelname,
                    "logger": record.name,
                    "message": record.getMessage(),
                    "module": record.module,
                    "function": record.funcName,
                    "line": record.lineno,
                }
                
                if record.exc_info:
                    log_entry["exception"] = self.formatException(record.exc_info)
                
                return json.dumps(log_entry)
        
        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(
            fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    if enable_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        console_handler.setLevel(log_level_obj)
        root_logger.addHandler(console_handler)
    
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.handlers.RotatingFileHandler(
            filename=log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(log_level_obj)
        root_logger.addHandler(file_handler)
    
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("transformers").setLevel(logging.WARNING)
    logging.getLogger("torch").setLevel(logging.WARNING)
    logging.getLogger("vllm").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def setup_uvicorn_logging(
    log_file: Optional[Path] = None,
    access_log_file: Optional[Path] = None,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
) -> dict:
    """Set up Uvicorn logging configuration.
    
    Args:
        log_file: Path to main log file
        access_log_file: Path to access log file
        max_bytes: Maximum size of log file before rotation
        backup_count: Number of backup files to keep
        
    Returns:
        Uvicorn logging configuration dict
    """
    config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
            "access": {
                "format": '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
        },
        "handlers": {
            "default": {
                "formatter": "default",
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stdout",
            },
            "access": {
                "formatter": "access",
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stdout",
            },
        },
        "loggers": {
            "uvicorn": {"handlers": ["default"], "level": "INFO", "propagate": False},
            "uvicorn.error": {"handlers": ["default"], "level": "INFO", "propagate": False},
            "uvicorn.access": {"handlers": ["access"], "level": "INFO", "propagate": False},
        },
    }
    
    # Add file handlers if specified
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        config["handlers"]["file"] = {
            "formatter": "default",
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(log_file),
            "maxBytes": max_bytes,
            "backupCount": backup_count,
            "encoding": "utf-8",
        }
        # Add file handler to loggers
        config["loggers"]["uvicorn"]["handlers"].append("file")
        config["loggers"]["uvicorn.error"]["handlers"].append("file")
    
    if access_log_file:
        access_log_file.parent.mkdir(parents=True, exist_ok=True)
        config["handlers"]["access_file"] = {
            "formatter": "access",
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(access_log_file),
            "maxBytes": max_bytes,
            "backupCount": backup_count,
            "encoding": "utf-8",
        }
        config["loggers"]["uvicorn.access"]["handlers"].append("access_file")
    
    return config


class ProductionLogger:
    """Production logging utilities."""
    
    @staticmethod
    def setup_for_production(
        logs_dir: Path,
        app_name: str = "llm_playground",
        log_level: str = "INFO",
        enable_console: bool = False,  # Disable console in production
        json_format: bool = True,  # Enable structured logging
    ) -> None:
        """Set up logging for production environment.
        
        Args:
            logs_dir: Directory to store log files
            app_name: Application name for log files
            log_level: Logging level
            enable_console: Whether to enable console logging
            json_format: Whether to use JSON format
        """
        logs_dir.mkdir(parents=True, exist_ok=True)
        
        # Main application log
        app_log_file = logs_dir / f"{app_name}.log"
        
        setup_logging(
            log_level=log_level,
            log_file=app_log_file,
            enable_console=enable_console,
            json_format=json_format,
        )
    
    @staticmethod
    def setup_for_development(
        log_level: str = "DEBUG",
        logs_dir: Optional[Path] = None,
    ) -> None:
        """Set up logging for development environment.
        
        Args:
            log_level: Logging level
            logs_dir: Optional directory to also write logs to files
        """
        log_file = None
        if logs_dir:
            logs_dir.mkdir(parents=True, exist_ok=True)
            log_file = logs_dir / "development.log"
        
        setup_logging(
            log_level=log_level,
            log_file=log_file,
            enable_console=True,
            json_format=False,
        )
