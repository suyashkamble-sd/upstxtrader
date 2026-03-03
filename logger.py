"""Logging module for trading system."""

import logging
import logging.handlers
from datetime import datetime
from pathlib import Path
from typing import Optional
from config import Config


class TradingLogger:
    """Production-grade logger for trading system."""
    
    def __init__(self, config: Config, name: str = "UpstoxTrader"):
        """Initialize logger with file and console handlers."""
        self.config = config
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, config.log.log_level))
        
        # Remove existing handlers
        self.logger.handlers.clear()
        
        # Create formatter
        formatter = logging.Formatter(
            fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # Console handler
        if config.log.console_output:
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(formatter)
            self.logger.addHandler(console_handler)
        
        # File handler with rotation
        if config.log.file_output:
            log_dir = Path(config.log.log_file).parent
            log_dir.mkdir(parents=True, exist_ok=True)
            
            file_handler = logging.handlers.RotatingFileHandler(
                filename=config.log.log_file,
                maxBytes=config.log.max_file_size,
                backupCount=config.log.backup_count
            )
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
    
    def debug(self, msg: str, *args, **kwargs) -> None:
        """Log debug message."""
        self.logger.debug(msg, *args, **kwargs)
    
    def info(self, msg: str, *args, **kwargs) -> None:
        """Log info message."""
        self.logger.info(msg, *args, **kwargs)
    
    def warning(self, msg: str, *args, **kwargs) -> None:
        """Log warning message."""
        self.logger.warning(msg, *args, **kwargs)
    
    def error(self, msg: str, *args, **kwargs) -> None:
        """Log error message."""
        self.logger.error(msg, *args, **kwargs)
    
    def critical(self, msg: str, *args, **kwargs) -> None:
        """Log critical message."""
        self.logger.critical(msg, *args, **kwargs)
    
    def log_trade(self, trade_info: dict) -> None:
        """Log trade execution with structured format."""
        trade_str = " | ".join([f"{k}={v}" for k, v in trade_info.items()])
        self.info(f"TRADE: {trade_str}")
    
    def log_signal(self, signal_info: dict) -> None:
        """Log trading signal."""
        signal_str = " | ".join([f"{k}={v}" for k, v in signal_info.items()])
        self.info(f"SIGNAL: {signal_str}")
    
    def log_risk_check(self, check_info: dict) -> None:
        """Log risk management check."""
        check_str = " | ".join([f"{k}={v}" for k, v in check_info.items()])
        self.info(f"RISK_CHECK: {check_str}")


# Global logger instance
_logger: Optional[TradingLogger] = None


def get_logger(config: Optional[Config] = None) -> TradingLogger:
    """Get or create global logger instance."""
    global _logger
    if _logger is None:
        if config is None:
            from config import get_config
            config = get_config()
        _logger = TradingLogger(config)
    return _logger
