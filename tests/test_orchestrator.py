"""Tests for Arbitrage Orchestrator."""

import pytest
import json
from pathlib import Path

from arbitrage_system.src.orchestrator import (
    ArbitrageOrchestrator,
    Config,
    Metrics,
    create_orchestrator,
    main,
)

from datetime import datetime


class TestConfig:
    """Tests for Config class."""
    
    def test_default_config(self):
        """Test default configuration."""
        config = Config()
        
        assert config.poll_interval_ms == 1000
        assert config.max_concurrent_trades == 5
        assert config.execution_timeout_s == 30
        assert config.restart_delay_s == 5
        assert config.cb_max_drawdown == 0.05
        assert config.cb_max_latency_ms == 500
        assert config.cb_max_consecutive_loss == 3
        assert config.cb_max_exposure == 10000.0
        assert config.cb_max_daily_loss == 5000.0
    
    def test_config_load_from_file(self, tmp_path):
        """Test loading config from JSON file."""
        config_path = tmp_path / "config.json"
        
        config_data = {
            "poll_interval_ms": 500,
            "max_concurrent_trades": 10,
            "execution_timeout_s": 60,
            "restart_delay_s": 10,
            "cb_max_drawdown": 0.10,
            "cb_max_latency_ms": 300,
            "cb_max_consecutive_loss": 5,
            "cb_max_exposure": 50000.0,
            "cb_max_daily_loss": 10000.0,
        }
        
        with open(config_path, 'w') as f:
            json.dump(config_data, f)
        
        config = Config(str(config_path))
        
        assert config.poll_interval_ms == 500
        assert config.max_concurrent_trades == 10
        assert config.execution_timeout_s == 60
        assert config.restart_delay_s == 10
        assert config.cb_max_drawdown == 0.10
        assert config.cb_max_latency_ms == 300
        assert config.cb_max_consecutive_loss == 5
        assert config.cb_max_exposure == 50000.0
        assert config.cb_max_daily_loss == 10000.0


class TestMetrics:
    """Tests for Metrics class."""
    
    def test_initial_metrics(self):
        """Test initial metrics state."""
        metrics = Metrics()
        
        assert metrics.messages_processed == 0
        assert metrics.opportunities_detected == 0
        assert metrics.trades_executed == 0
        assert metrics.trades_failed == 0
        assert metrics.total_profit_usd == 0.0
        assert metrics.circuit_breaker_trips == 0
    
    def test_record_message(self):
        """Test message recording."""
        metrics = Metrics()
        
        metrics.record_message()
        assert metrics.messages_processed == 1
        
        metrics.record_message()
        assert metrics.messages_processed == 2
    
    def test_record_opportunity(self):
        """Test opportunity recording."""
        metrics = Metrics()
        
        metrics.record_opportunity()
        assert metrics.opportunities_detected == 1
    
    def test_record_trade(self):
        """Test trade recording."""
        metrics = Metrics()
        
        # Successful trade
        metrics.record_trade(success=True, profit_usd=10.5)
        assert metrics.trades_executed == 1
        assert metrics.total_profit_usd == 10.5
        
        # Failed trade
        metrics.record_trade(success=False)
        assert metrics.trades_failed == 1
    
    def test_record_circuit_breaker(self):
        """Test circuit breaker recording."""
        metrics = Metrics()
        
        metrics.record_circuit_breaker()
        assert metrics.circuit_breaker_trips == 1
    
    def test_record_latency(self):
        """Test latency recording."""
        metrics = Metrics()
        
        metrics.record_latency(100.0)
        metrics.record_latency(200.0)
        metrics.record_latency(300.0)
        
        assert len(metrics.latency_samples) == 3
        assert metrics.avg_latency_ms() == 200.0
    
    def test_get_summary(self):
        """Test metrics summary."""
        metrics = Metrics()
        
        # Record some data
        metrics.record_message()
        metrics.record_opportunity()
        metrics.record_trade(success=True, profit_usd=5.0)
        metrics.record_latency(150.0)
        
        summary = metrics.get_summary()
        
        assert 'uptime_s' in summary
        assert 'messages_processed' in summary
        assert 'opportunities_detected' in summary
        assert 'trades_executed' in summary
        assert 'total_profit_usd' in summary
        assert 'avg_latency_ms' in summary
        assert summary['messages_processed'] == 1
        assert summary['opportunities_detected'] == 1
        assert summary['trades_executed'] == 1
        assert summary['avg_latency_ms'] == 150.0


class TestOrchestrator:
    """Tests for ArbitrageOrchestrator."""
    
    def test_create_orchestrator(self):
        """Test orchestrator creation."""
        config = Config()
        orchestrator = ArbitrageOrchestrator(config)
        
        assert orchestrator.config == config
        assert orchestrator.engine is not None
        assert orchestrator.metrics is not None
        assert orchestrator.circuit_breaker is not None
        assert orchestrator.execution_wrapper is not None
        assert orchestrator.running is False
    
    def test_factory_function(self):
        """Test orchestrator factory."""
        orchestrator = create_orchestrator()
        
        assert orchestrator is not None
        assert isinstance(orchestrator, ArbitrageOrchestrator)


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
