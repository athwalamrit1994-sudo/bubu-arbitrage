"""Structured logging for Arbitrage System v2.0."""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

from src.config.models import LoggingConfig, LogLevel


class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add extra fields if present
        if hasattr(record, "extra_data"):
            log_data.update(record.extra_data)
        
        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(log_data)


class ArbitrageLogger:
    """Custom logger for arbitrage system."""
    
    def __init__(self, name: str, config: Optional[LoggingConfig] = None):
        self.name = name
        self.config = config or LoggingConfig()
        self._logger = logging.getLogger(name)
        self._logger.setLevel(self.config.level.value)
        
        # Clear existing handlers
        self._logger.handlers.clear()
        
        # Add console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(self.config.level.value)
        
        # Use JSON formatter for structured logging
        if self.config.format == "json":
            formatter = JSONFormatter()
        else:
            formatter = logging.Formatter(self.config.format)
        
        console_handler.setFormatter(formatter)
        self._logger.addHandler(console_handler)
        
        # Add file handler if configured
        if self.config.file:
            file_path = Path(self.config.file)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            if self.config.rotation:
                from logging.handlers import RotatingFileHandler
                file_handler = RotatingFileHandler(
                    file_path,
                    maxBytes=self.config.max_bytes,
                    backupCount=self.config.backup_count
                )
            else:
                file_handler = logging.FileHandler(file_path)
            
            file_handler.setLevel(self.config.level.value)
            file_handler.setFormatter(formatter)
            self._logger.addHandler(file_handler)
    
    def _log(self, level: int, message: str, extra: Optional[Dict[str, Any]] = None):
        """Internal log method with extra data support."""
        extra_attrs = {"extra_data": extra} if extra else {}
        self._logger.log(level, message, extra=extra_attrs)
    
    def debug(self, message: str, **extra):
        """Log debug message."""
        self._log(logging.DEBUG, message, extra)
    
    def info(self, message: str, **extra):
        """Log info message."""
        self._log(logging.INFO, message, extra)
    
    def warning(self, message: str, **extra):
        """Log warning message."""
        self._log(logging.WARNING, message, extra)
    
    def error(self, message: str, **extra):
        """Log error message."""
        self._log(logging.ERROR, message, extra)
    
    def critical(self, message: str, **extra):
        """Log critical message."""
        self._log(logging.CRITICAL, message, extra)
    
    def trade_execution(self, trade_id: str, market: str, profit: float, **extra):
        """Log trade execution with structured data."""
        self.info(
            f"Trade executed: {trade_id}",
            event_type="trade_execution",
            trade_id=trade_id,
            market=market,
            profit=profit,
            **extra
        )
    
    def arbitrage_opportunity(self, market_a: str, market_b: str, spread: float, **extra):
        """Log arbitrage opportunity detection."""
        self.info(
            f"Arbitrage opportunity: {market_a} vs {market_b}",
            event_type="arbitrage_opportunity",
            market_a=market_a,
            market_b=market_b,
            spread=spread,
            **extra
        )
    
    def circuit_breaker_triggered(self, reason: str, value: float, threshold: float, **extra):
        """Log circuit breaker trigger."""
        self.warning(
            f"Circuit breaker triggered: {reason}",
            event_type="circuit_breaker_triggered",
            reason=reason,
            value=value,
            threshold=threshold,
            **extra
        )


# Global logger instance
_global_logger: Optional[ArbitrageLogger] = None


def get_logger(name: str = "arbitrage", config: Optional[LoggingConfig] = None) -> ArbitrageLogger:
    """Get global logger instance."""
    global _global_logger
    
    if _global_logger is None:
        _global_logger = ArbitrageLogger(name, config)
    
    return _global_logger


def setup_logging(config: Optional[LoggingConfig] = None) -> ArbitrageLogger:
    """Setup logging with configuration."""
    global _global_logger
    _global_logger = ArbitrageLogger("arbitrage", config)
    return _global_logger
