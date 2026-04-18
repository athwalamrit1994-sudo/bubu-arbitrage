"""Unit tests for logging module."""

import json
import os
import tempfile
from pathlib import Path
import logging

import pytest

from src.logging.logger import (
    ArbitrageLogger,
    JSONFormatter,
    get_logger,
    setup_logging,
)
from src.config.models import LoggingConfig, LogLevel


class TestJSONFormatter:
    """Tests for JSONFormatter."""

    def test_format_basic(self):
        """Should format log record as JSON."""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None
        )
        
        output = formatter.format(record)
        data = json.loads(output)
        
        assert data["level"] == "INFO"
        assert data["message"] == "Test message"
        assert "timestamp" in data

    def test_format_with_extra(self):
        """Should include extra data in JSON."""
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None
        )
        record.extra_data = {"trade_id": "123", "profit": 0.01}
        
        output = formatter.format(record)
        data = json.loads(output)
        
        assert data["trade_id"] == "123"
        assert data["profit"] == 0.01


class TestArbitrageLogger:
    """Tests for ArbitrageLogger."""

    def test_logger_creation(self):
        """Should create logger with config."""
        config = LoggingConfig(level=LogLevel.DEBUG)
        logger = ArbitrageLogger("test", config)
        
        assert logger.name == "test"
        assert logger.config.level == LogLevel.DEBUG

    def test_logger_levels(self, caplog):
        """Should log at different levels."""
        config = LoggingConfig(level=LogLevel.DEBUG)
        logger = ArbitrageLogger("test", config)
        
        with caplog.at_level(logging.DEBUG):
            logger.debug("debug message")
            logger.info("info message")
            logger.warning("warning message")
            logger.error("error message")
        
        assert "debug message" in caplog.text
        assert "info message" in caplog.text
        assert "warning message" in caplog.text
        assert "error message" in caplog.text

    def test_trade_execution_logging(self, caplog):
        """Should log trade execution with structured data."""
        config = LoggingConfig(format="json")
        logger = ArbitrageLogger("test", config)
        
        with caplog.at_level(logging.INFO):
            logger.trade_execution("trade-123", "market-abc", 0.05)
        
        # Check JSON output
        assert "trade-123" in caplog.text
        assert "market-abc" in caplog.text

    def test_arbitrage_opportunity_logging(self, caplog):
        """Should log arbitrage opportunity."""
        config = LoggingConfig(format="json")
        logger = ArbitrageLogger("test", config)
        
        with caplog.at_level(logging.INFO):
            logger.arbitrage_opportunity("market-a", "market-b", 0.01)
        
        assert "arbitrage opportunity" in caplog.text.lower()

    def test_circuit_breaker_logging(self, caplog):
        """Should log circuit breaker triggers."""
        config = LoggingConfig(level=LogLevel.WARNING)
        logger = ArbitrageLogger("test", config)
        
        with caplog.at_level(logging.WARNING):
            logger.circuit_breaker_triggered("max_drawdown", 0.08, 0.05)
        
        assert "circuit breaker" in caplog.text.lower()


class TestGetLogger:
    """Tests for get_logger function."""

    def test_global_instance(self):
        """Should return same global instance."""
        from src.logging.logger import _global_logger
        
        # Reset global
        import src.logging.logger as logger_module
        original = logger_module._global_logger
        logger_module._global_logger = None
        
        try:
            logger1 = get_logger("arbitrage")
            logger2 = get_logger("arbitrage")
            
            assert logger1 is logger2
        finally:
            logger_module._global_logger = original


class TestSetupLogging:
    """Tests for setup_logging function."""

    def test_setup_with_config(self):
        """Should setup logging with config."""
        config = LoggingConfig(level=LogLevel.INFO)
        logger = setup_logging(config)
        
        assert logger.config.level == LogLevel.INFO

    def test_setup_default(self):
        """Should setup logging with defaults."""
        logger = setup_logging()
        
        assert logger is not None
