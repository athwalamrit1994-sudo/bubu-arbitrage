"""Unit tests for configuration module."""

import pytest
import tempfile
from pathlib import Path
from datetime import timedelta

from src.config.models import (
    AppConfig, TradingConfig, CircuitBreakerConfig, 
    RiskLimitsConfig, ExchangeConfig, SecretsConfig
)
from src.config.loader import load_config, load_secrets, get_full_config, ConfigWatcher


class TestTradingConfig:
    """Tests for TradingConfig model."""
    
    def test_default_values(self):
        """Should have sensible defaults."""
        config = TradingConfig()
        
        assert config.poll_interval_ms == 1000
        assert config.max_concurrent_trades == 5
        assert config.execution_timeout_s == 30
        assert config.dry_run is True
        assert config.min_profit_threshold == 0.02
        
    def test_custom_values(self):
        """Should accept custom values."""
        config = TradingConfig(
            poll_interval_ms=500,
            max_concurrent_trades=10,
            min_profit_threshold=0.05
        )
        
        assert config.poll_interval_ms == 500
        assert config.max_concurrent_trades == 10
        assert config.min_profit_threshold == 0.05
        
    def test_validation_error_low_values(self):
        """Should validate minimum values."""
        with pytest.raises(ValueError):
            TradingConfig(poll_interval_ms=50)  # Below minimum 100
            
    def test_validation_error_negative(self):
        """Should reject negative values."""
        with pytest.raises(ValueError):
            TradingConfig(max_slippage=-0.01)


class TestCircuitBreakerConfig:
    """Tests for CircuitBreakerConfig model."""
    
    def test_default_values(self):
        """Should have sensible defaults."""
        config = CircuitBreakerConfig()
        
        assert config.max_drawdown == 0.05
        assert config.max_latency_ms == 500
        assert config.max_consecutive_loss == 3
        
    def test_drawdown_range(self):
        """Should reject drawdown > 1."""
        with pytest.raises(ValueError):
            CircuitBreakerConfig(max_drawdown=1.5)


class TestRiskLimitsConfig:
    """Tests for RiskLimitsConfig model."""
    
    def test_default_values(self):
        """Should have sensible defaults."""
        config = RiskLimitsConfig()
        
        assert config.max_position_size == 1000.0
        assert config.max_daily_loss == 100.0
        assert config.max_trades_per_hour == 10


class TestExchangeConfig:
    """Tests for ExchangeConfig model."""
    
    def test_default_values(self):
        """Should have sensible defaults."""
        config = ExchangeConfig(base_url="https://example.com")
        
        assert config.enabled is True
        assert config.timeout_seconds == 30
        assert config.rate_limit_per_minute == 60
        assert config.base_url == "https://example.com"


class TestAppConfig:
    """Tests for AppConfig model."""
    
    def test_default_values(self):
        """Should have nested defaults."""
        config = AppConfig()
        
        assert config.env == "development"
        assert config.log_level == "INFO"
        assert isinstance(config.trading, TradingConfig)
        assert isinstance(config.circuit_breaker, CircuitBreakerConfig)
        assert isinstance(config.risk_limits, RiskLimitsConfig)
        
    def test_env_validation(self):
        """Should validate environment names."""
        with pytest.raises(ValueError):
            AppConfig(env="invalid")
            
        # These should work
        assert AppConfig(env="development").env == "development"
        assert AppConfig(env="staging").env == "staging"
        assert AppConfig(env="production").env == "production"


class TestLoadConfig:
    """Tests for load_config function."""
    
    def test_loads_yaml_file(self, tmp_path):
        """Should load config from YAML."""
        config_file = tmp_path / "test.yaml"
        config_file.write_text("""
env: production
log_level: DEBUG
trading:
  poll_interval_ms: 500
  dry_run: false
""")
        
        config = load_config(config_file)
        
        assert config.env == "production"
        assert config.log_level == "DEBUG"
        assert config.trading.poll_interval_ms == 500
        assert config.trading.dry_run is False
        
    def test_loads_json_file(self, tmp_path):
        """Should load config from JSON."""
        config_file = tmp_path / "test.json"
        config_file.write_text('{"env": "staging", "log_level": "WARNING"}')
        
        config = load_config(config_file)
        
        assert config.env == "staging"
        assert config.log_level == "WARNING"
        
    def test_default_config_when_no_file(self):
        """Should return defaults when file not found."""
        config = load_config(Path("/nonexistent/config.yaml"))
        
        assert config.env == "development"  # Default
        assert isinstance(config.trading, TradingConfig)


class TestConfigWatcher:
    """Tests for ConfigWatcher."""
    
    def test_loads_config_on_first_call(self, tmp_path):
        """Should load config on first get_config call."""
        config_file = tmp_path / "test.yaml"
        config_file.write_text("env: production\n")
        
        watcher = ConfigWatcher(config_file)
        config = watcher.get_config()
        
        assert config.env == "production"
        
    def test_reloads_on_change(self, tmp_path):
        """Should reload config when file changes."""
        config_file = tmp_path / "test.yaml"
        config_file.write_text("env: development\n")
        
        watcher = ConfigWatcher(config_file)
        config1 = watcher.get_config()
        assert config1.env == "development"
        
        # Simulate file change
        import time
        time.sleep(0.1)
        config_file.write_text("env: production\n")
        
        config2 = watcher.get_config()
        assert config2.env == "production"


class TestSecretsConfig:
    """Tests for SecretsConfig model."""
    
    def test_defaults_are_none(self):
        """Should default to None when no env vars."""
        # This test assumes no env vars are set
        secrets = SecretsConfig()
        
        assert secrets.kalshi_api_key is None
        assert secrets.polymarket_api_key is None
