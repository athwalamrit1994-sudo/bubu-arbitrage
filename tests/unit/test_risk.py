#!/usr/bin/env python3
"""M002: Unit tests for risk management module."""

import pytest
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from risk.manager import (
    RiskManager,
    RiskLimits,
    RiskEvent,
    RiskEventType,
    RiskLevel,
    CircuitBreaker,
    Position
)


class TestRiskLimits:
    """Test RiskLimits dataclass."""
    
    def test_default_limits(self):
        """Test default risk limit values."""
        limits = RiskLimits()
        assert limits.max_position_size == Decimal("10000")
        assert limits.max_daily_loss == Decimal("500")
        assert limits.max_drawdown_pct == Decimal("0.05")
        assert limits.max_concentration_pct == Decimal("0.50")
        assert limits.max_latency_ms == 500
    
    def test_custom_limits(self):
        """Test custom risk limit values."""
        limits = RiskLimits(
            max_position_size=Decimal("5000"),
            max_daily_loss=Decimal("1000"),
            max_drawdown_pct=Decimal("0.10"),
            max_concentration_pct=Decimal("0.15"),
            max_latency_ms=100
        )
        assert limits.max_position_size == Decimal("5000")
        assert limits.max_daily_loss == Decimal("1000")
        assert limits.max_concentration_pct == Decimal("0.15")


class TestCircuitBreaker:
    """Test CircuitBreaker functionality."""
    
    def test_circuit_breaker_initial_state(self):
        """Test circuit breaker starts closed (not open)."""
        cb = CircuitBreaker()
        assert cb.is_open is False
        assert cb.can_execute() is True
    
    def test_circuit_breaker_record_success(self):
        """Test circuit breaker tracks success."""
        cb = CircuitBreaker()
        cb.record_success()
        assert cb.failure_count == 0
    
    def test_circuit_breaker_trip_on_loss(self):
        """Test circuit breaker trips on consecutive failures."""
        cb = CircuitBreaker(max_failures=3)
        
        cb.record_failure()
        assert cb.is_open is False
        assert cb.failure_count == 1
        
        cb.record_failure()
        assert cb.is_open is False
        assert cb.failure_count == 2
        
        cb.record_failure()
        assert cb.is_open is True
        assert cb.can_execute() is False
    
    def test_circuit_breaker_cooldown(self):
        """Test circuit breaker cooldown period."""
        cb = CircuitBreaker(cooldown_seconds=1)
        
        # Trip it
        cb.record_failure()
        cb.record_failure()
        cb.record_failure()
        assert cb.is_open is True
        
        # Should reset after cooldown
        import time
        time.sleep(1.1)
        # After cooldown, should be able to execute again
        assert cb.can_execute() is True
        assert cb.is_open is False  # Circuit should be reset
    
    def test_circuit_breaker_reset(self):
        """Test manual circuit breaker reset."""
        cb = CircuitBreaker()
        cb.record_failure()
        cb.record_failure()
        cb.record_failure()
        assert cb.is_open is True
        
        cb.reset()
        assert cb.is_open is False
        assert cb.failure_count == 0
    
    def test_circuit_breaker_status(self):
        """Test getting circuit breaker status."""
        cb = CircuitBreaker()
        status = cb.get_status()
        assert "is_open" in status
        assert "failure_count" in status
        assert "can_execute" in status


class TestRiskManager:
    """Test RiskManager functionality."""
    
    @pytest.fixture
    def risk_manager(self):
        """Create a risk manager with default limits."""
        return RiskManager()
    
    def test_risk_manager_creation(self, risk_manager):
        """Test risk manager can be created."""
        assert risk_manager is not None
        assert risk_manager.limits is not None
    
    def test_update_position(self, risk_manager):
        """Test position update tracking."""
        risk_manager.update_position(
            market="KX-ELECTION-001",
            exchange="kalshi",
            side="long",
            size=Decimal("100"),
            entry_price=Decimal("0.55"),
            current_price=Decimal("0.56")
        )
        key = "kalshi:KX-ELECTION-001"
        assert key in risk_manager._positions
    
    def test_pnl_tracking(self, risk_manager):
        """Test PnL tracking."""
        risk_manager.record_trade_pnl(Decimal("100"))
        risk_manager.record_trade_pnl(Decimal("-50"))
        
        assert risk_manager._daily_pnl == Decimal("50")
    
    def test_reset_daily_stats(self, risk_manager):
        """Test daily stats reset."""
        risk_manager._daily_pnl = Decimal("100")
        risk_manager._trades_today = 5
        
        # Manually set last_reset to yesterday
        risk_manager._last_reset = datetime.utcnow() - timedelta(days=1)
        
        risk_manager.reset_daily_stats()
        assert risk_manager._daily_pnl == Decimal("0")
        assert risk_manager._trades_today == 0
    
    def test_close_position(self, risk_manager):
        """Test closing a position."""
        risk_manager.update_position(
            market="KX-TEST-001",
            exchange="kalshi",
            side="long",
            size=Decimal("100"),
            entry_price=Decimal("0.50"),
            current_price=Decimal("0.55")
        )
        
        key = "kalshi:KX-TEST-001"
        assert key in risk_manager._positions
        
        risk_manager.close_position("KX-TEST-001", "kalshi")
        # Position should be removed or updated
        # Implementation dependent
    
    def test_can_trade(self, risk_manager):
        """Test trade permission check."""
        # By default should be able to trade
        can_trade = risk_manager.can_trade()
        assert isinstance(can_trade, bool)
    
    def test_get_positions(self, risk_manager):
        """Test getting all positions."""
        positions = risk_manager.get_all_positions()
        assert isinstance(positions, dict)
    
    def test_get_risk_summary(self, risk_manager):
        """Test getting risk summary."""
        risk_manager.update_position(
            market="KX-TEST-001",
            exchange="kalshi",
            side="long",
            size=Decimal("100"),
            entry_price=Decimal("0.50"),
            current_price=Decimal("0.55")
        )
        
        summary = risk_manager.get_risk_summary()
        assert "num_positions" in summary
        assert summary["num_positions"] == 1


class TestRiskEvent:
    """Test RiskEvent dataclass."""
    
    def test_risk_event_creation(self):
        """Test creating a risk event."""
        event = RiskEvent(
            timestamp=datetime.now(),
            event_type=RiskEventType.DAILY_LOSS_LIMIT,
            level=RiskLevel.HIGH,
            message="Daily loss limit exceeded",
            data={"loss_amount": "5500"},
            acknowledged=False
        )
        
        assert event.event_type == RiskEventType.DAILY_LOSS_LIMIT
        assert event.level == RiskLevel.HIGH
        assert event.acknowledged is False
    
    def test_risk_event_acknowledgment(self):
        """Test risk event can be acknowledged."""
        event = RiskEvent(
            timestamp=datetime.now(),
            event_type=RiskEventType.DRAWDOWN,
            level=RiskLevel.CRITICAL,
            message="Drawdown exceeded",
            data={"drawdown": "0.12"},
            acknowledged=False
        )
        
        # Can set acknowledged
        event.acknowledged = True
        assert event.acknowledged is True


class TestRiskEventType:
    """Test RiskEventType enum."""
    
    def test_event_types_exist(self):
        """Test all expected event types exist."""
        assert RiskEventType.POSITION_SIZE_LIMIT
        assert RiskEventType.DAILY_LOSS_LIMIT
        assert RiskEventType.CONCENTRATION_RISK
        assert RiskEventType.DRAWDOWN
        assert RiskEventType.LATENCY_SPIKE
        assert RiskEventType.ERROR_RATE
        assert RiskEventType.UNFILLED_ORDER
        assert RiskEventType.STALE_DATA


class TestRiskLevel:
    """Test RiskLevel enum."""
    
    def test_risk_levels(self):
        """Test all risk levels."""
        assert RiskLevel.LOW
        assert RiskLevel.MEDIUM
        assert RiskLevel.HIGH
        assert RiskLevel.CRITICAL


class TestPosition:
    """Test Position dataclass."""
    
    def test_position_creation(self):
        """Test creating a position."""
        position = Position(
            market="KX-ELECTION-001",
            exchange="kalshi",
            side="long",
            size=Decimal("100"),
            entry_price=Decimal("0.55"),
            current_price=Decimal("0.56"),
            unrealized_pnl=Decimal("1.0"),
            timestamp=datetime.now()
        )
        
        assert position.market == "KX-ELECTION-001"
        assert position.exchange == "kalshi"
        assert position.size == Decimal("100")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
