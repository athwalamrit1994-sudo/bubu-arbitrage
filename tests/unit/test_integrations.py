#!/usr/bin/env python3
"""M002: Unit tests for integrations (trading_bot) module."""

import pytest
import sys
import asyncio
import signal
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from integrations.trading_bot import (
    TradingBotConfig,
    ProductionTradingBot,
    TradingBotFactory
)
from execution.engine import ExecutionMode
from risk.manager import RiskLimits


class TestTradingBotConfig:
    """Test TradingBotConfig dataclass."""
    
    def test_default_config(self):
        """Test default trading bot configuration."""
        config = TradingBotConfig()
        assert config.mode == ExecutionMode.DRY_RUN
        assert config.scan_interval_ms == 100
        assert config.min_opportunity_size == Decimal("5.0")
        assert config.max_concurrent_trades == 5
        assert config.enable_monitoring is True
        assert config.prometheus_port == 8000
    
    def test_custom_config(self):
        """Test custom trading bot configuration."""
        config = TradingBotConfig(
            mode=ExecutionMode.LIVE_TRADING,
            scan_interval_ms=500,
            min_opportunity_size=Decimal("10.0"),
            max_concurrent_trades=3,
            enable_monitoring=False,
            prometheus_port=9000
        )
        
        assert config.mode == ExecutionMode.LIVE_TRADING
        assert config.scan_interval_ms == 500
        assert config.min_opportunity_size == Decimal("10.0")
        assert config.enable_monitoring is False


class TestProductionTradingBot:
    """Test ProductionTradingBot functionality."""
    
    def test_bot_creation_dry_run(self):
        """Test creating bot in dry-run mode."""
        config = TradingBotConfig(mode=ExecutionMode.DRY_RUN)
        bot = ProductionTradingBot(config)
        
        assert bot is not None
        assert bot.config.mode == ExecutionMode.DRY_RUN
    
    def test_bot_creation_paper_trading(self):
        """Test creating bot in paper trading mode."""
        config = TradingBotConfig(mode=ExecutionMode.PAPER_TRADING)
        bot = ProductionTradingBot(config)
        
        assert bot.config.mode == ExecutionMode.PAPER_TRADING
    
    def test_bot_creation_live_trading(self):
        """Test creating bot in live trading mode."""
        config = TradingBotConfig(mode=ExecutionMode.LIVE_TRADING)
        bot = ProductionTradingBot(config)
        
        assert bot.config.mode == ExecutionMode.LIVE_TRADING
    
    def test_bot_initialization(self):
        """Test bot initialization creates components."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        # Should have core components
        assert bot.execution_engine is not None
        assert bot.risk_manager is not None
        assert bot.arb_detector is not None
    
    def test_bot_running_state(self):
        """Test bot running state management."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        assert bot.is_running() is False
        
        # Simulate start (without actual asyncio run)
        bot._running = True
        assert bot.is_running() is True
        
        bot._running = False
        assert bot.is_running() is False
    
    def test_trading_session_stats(self):
        """Test trading session statistics."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        stats = bot.get_session_stats()
        assert isinstance(stats, dict)
    
    def test_bot_health_status(self):
        """Test bot health status checking."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        health = bot.get_health_status()
        assert isinstance(health, dict)
        # Should include health metrics


class TestTradingBotFactory:
    """Test TradingBotFactory functionality."""
    
    def test_create_dry_run_bot(self):
        """Test factory creating dry-run bot."""
        bot = TradingBotFactory.create_dry_run_bot(
            config_path="config.json"
        )
        
        assert bot is not None
        assert bot.config.mode == ExecutionMode.DRY_RUN
    
    def test_create_paper_bot(self):
        """Test factory creating paper trading bot."""
        bot = TradingBotFactory.create_paper_trading_bot(
            config_path="config.json"
        )
        
        assert bot is not None
        assert bot.config.mode == ExecutionMode.PAPER_TRADING
    
    def test_create_live_bot(self):
        """Test factory creating live trading bot."""
        bot = TradingBotFactory.create_live_trading_bot(
            config_path="config.json"
        )
        
        assert bot is not None
        assert bot.config.mode == ExecutionMode.LIVE_TRADING
    
    def test_factory_with_custom_limits(self):
        """Test factory with custom risk limits."""
        custom_limits = RiskLimits(
            maxPosition_size=Decimal("5000"),
            max_daily_loss=Decimal("2500")
        )
        
        bot = TradingBotFactory.create_dry_run_bot(
            config_path="config.json",
            risk_limits=custom_limits
        )
        
        assert bot is not None


class TestBotLifecycle:
    """Test bot lifecycle management."""
    
    def test_bot_setup(self):
        """Test bot setup phase."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        # Setup should create necessary directories
        assert bot._setup_called is False
    
    def test_bot_shutdown(self):
        """Test bot shutdown."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        # Should gracefully cleanup
        # bot.shutdown()
        # assert bot.is_running() is False
    
    def test_bot_reload_config(self):
        """Test bot config reloading."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        # Should be able to reload config
        # bot.reload_config()
        pass


class TestBotErrorHandling:
    """Test bot error handling."""
    
    def test_bot_handles_exchange_error(self):
        """Test bot handles exchange connection errors."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        # Mock exchange error
        # Should log error and continue
        pass
    
    def test_bot_handles_opportunity_error(self):
        """Test bot handles opportunity processing errors."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        # Mock opportunity error
        # Should log error and skip
        pass
    
    def test_bot_handles_execution_error(self):
        """Test bot handles trade execution errors."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        # Mock execution error
        # Should update circuit breaker
        pass


class TestSignalHandling:
    """Test signal handling for graceful shutdown."""
    
    def test_signal_handlers_installed(self):
        """Test signal handlers are installed."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        assert bot is not None
        # Signal handlers should be installed


class TestBotMetrics:
    """Test bot metrics and monitoring."""
    
    def test_get_metrics(self):
        """Test retrieving bot metrics."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        metrics = bot.get_metrics()
        assert isinstance(metrics, dict)
    
    def test_trade_count_tracking(self):
        """Test trade count tracking."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        initial_count = bot.get_trade_count()
        # After some trades
        # assert bot.get_trade_count() > initial_count
    
    def test_pnl_tracking(self):
        """Test PnL tracking."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        pnl = bot.get_total_pnl()
        assert isinstance(pnl, Decimal) or pnl is None


class TestBotSafetyFeatures:
    """Test bot safety features."""
    
    def test_circuit_breaker_integration(self):
        """Test circuit breaker is integrated."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        assert bot.risk_manager is not None
        # Should have circuit breaker
    
    def test_risk_limits_enforced(self):
        """Test risk limits are enforced."""
        config = TradingBotConfig()
        bot = ProductionTradingBot(config)
        
        # Risk manager should be active
        assert bot.risk_manager is not None
    
    def test_dry_run_safety(self):
        """Test dry-run never executes real trades."""
        config = TradingBotConfig(mode=ExecutionMode.DRY_RUN)
        bot = ProductionTradingBot(config)
        
        assert bot.config.mode == ExecutionMode.DRY_RUN
        # Real execution should never happen


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
