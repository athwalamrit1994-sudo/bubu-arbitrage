"""Tests for Arbitrage Engine."""

import pytest
from datetime import datetime
from pydantic import ValidationError

from arbitrage_system.src.data_ingestion import (
    MarketSide,
    OrderBookSnapshot,
    OrderBookLevel,
    Venue,
)
from arbitrage_system.src.arbitrage_engine import (
    ArbitrageEngine,
    ArbitrageOpportunity,
    AtomicExecutionWrapper,
    CircuitBreaker,
    FeeCalculator,
    FeeSchedule,
    KalshiTieredFees,
    SlippageEstimator,
    create_arbitrage_engine,
    create_execution_wrapper,
    create_fee_calculator,
    create_slippage_estimator,
)


class TestFeeSchedule:
    """Tests for FeeSchedule."""
    
    def test_default_fees(self):
        """Test default fee rates."""
        schedule = FeeSchedule()
        assert schedule.taker_fee_rate == 0.0025
        assert schedule.maker_fee_rate == 0.0015
    
    def test_calculate_taker_fee(self):
        """Test taker fee calculation."""
        schedule = FeeSchedule()
        fee = schedule.calculate_taker_fee(100.0)
        assert fee == 0.25  # 0.25% of $100
    
    def test_calculate_maker_fee(self):
        """Test maker fee calculation."""
        schedule = FeeSchedule()
        fee = schedule.calculate_maker_fee(100.0)
        assert fee == 0.15  # 0.15% of $100


class TestKalshiTieredFees:
    """Tests for Kalshi tiered fee structure."""
    
    def test_volume_tier_1(self):
        """Test lowest volume tier."""
        calculator = KalshiTieredFees()
        rate, _ = calculator.get_volume_tier(5000)
        assert rate == 0.0035
    
    def test_volume_tier_2(self):
        """Test second volume tier."""
        calculator = KalshiTieredFees()
        rate, _ = calculator.get_volume_tier(25000)
        assert rate == 0.0030
    
    def test_volume_tier_3(self):
        """Test third volume tier."""
        calculator = KalshiTieredFees()
        rate, _ = calculator.get_volume_tier(75000)
        assert rate == 0.0025
    
    def test_volume_tier_4(self):
        """Test fourth volume tier."""
        calculator = KalshiTieredFees()
        rate, _ = calculator.get_volume_tier(250000)
        assert rate == 0.0020
    
    def test_volume_tier_5(self):
        """Test highest volume tier."""
        calculator = KalshiTieredFees()
        rate, _ = calculator.get_volume_tier(1000000)
        assert rate == 0.0015


class TestSlippageEstimator:
    """Tests for SlippageEstimator."""
    
    def test_estimate_slippage_with_liquidity(self):
        """Test slippage estimation with liquidity."""
        estimator = SlippageEstimator()
        
        order_book = OrderBookSnapshot(
            venue=Venue.POLYMARKET,
            market_id="test",
            event_name="Test",
            timestamp=datetime.now(),
            yes_levels=[
                OrderBookLevel(price=0.55, quantity=1000.0, total=550.0),
                OrderBookLevel(price=0.54, quantity=500.0, total=270.0),
                OrderBookLevel(price=0.53, quantity=300.0, total=159.0),
            ],
        )
        
        slippage, max_slippage = estimator.estimate_slippage(
            order_book, MarketSide.YES, 100.0
        )
        
        assert slippage >= 0
        assert max_slippage > 0
    
    def test_estimate_slippage_no_liquidity(self):
        """Test slippage estimation with no liquidity."""
        estimator = SlippageEstimator()
        
        order_book = OrderBookSnapshot(
            venue=Venue.POLYMARKET,
            market_id="test",
            event_name="Test",
            timestamp=datetime.now(),
            yes_levels=[],
        )
        
        slippage, max_slippage = estimator.estimate_slippage(
            order_book, MarketSide.YES, 100.0
        )
        
        assert slippage == 1.0  # Worst case
        assert max_slippage == 1.0
    
    def test_is_slippage_acceptable(self):
        """Test acceptable slippage check."""
        estimator = SlippageEstimator(max_acceptable_slippage=0.005)
        
        order_book = OrderBookSnapshot(
            venue=Venue.POLYMARKET,
            market_id="test",
            event_name="Test",
            timestamp=datetime.now(),
            yes_levels=[
                OrderBookLevel(price=0.55, quantity=1000.0, total=550.0),
            ],
        )
        
        result = estimator.is_slippage_acceptable(order_book, MarketSide.YES, 100.0)
        assert result is True


class TestArbitrageOpportunity:
    """Tests for ArbitrageOpportunity."""
    
    def test_profitable_opportunity(self):
        """Test profitable opportunity detection."""
        opportunity = ArbitrageOpportunity(
            market_id_poly="poly-1",
            market_id_kalshi="kalshi-1",
            event_name="Test Event",
            yes_price_poly=0.55,
            no_price_kalshi=0.48,
            synthetic_price=1.03,
            spread=0.03,
            fee_poly=0.0025,
            fee_kalshi=0.0035,
            net_spread=0.024,
            estimated_slippage=0.002,
        )
        
        assert opportunity.is_profitable() is True
        assert opportunity.profitUSD() == 0.024
    
    def test_unprofitable_opportunity(self):
        """Test unprofitable opportunity detection."""
        opportunity = ArbitrageOpportunity(
            market_id_poly="poly-1",
            market_id_kalshi="kalshi-1",
            event_name="Test Event",
            yes_price_poly=0.55,
            no_price_kalshi=0.45,
            synthetic_price=1.00,
            spread=0.00,
            fee_poly=0.0025,
            fee_kalshi=0.0035,
            net_spread=-0.006,
            estimated_slippage=0.002,
        )
        
        assert opportunity.is_profitable() is False


class TestCircuitBreaker:
    """Tests for CircuitBreaker."""
    
    def test_latency_check(self):
        """Test latency check."""
        breaker = CircuitBreaker(max_latency_ms=500)
        assert breaker.check_latency(latency_ms=250) is True
        assert breaker.check_latency(latency_ms=600) is False
    
    def test_drawdown_check(self):
        """Test drawdown check."""
        breaker = CircuitBreaker(max_drawdown=0.05)
        
        # Within limits (only 3% drawdown)
        assert breaker.check_drawdown(current_balance=97000) is True
        
        # At or above max drawdown threshold (5%)
        assert breaker.check_drawdown(current_balance=95000) is False
        
        # Well above threshold (15% drawdown)
        assert breaker.check_drawdown(current_balance=85000) is False
    
    def test_consecutive_loss_check(self):
        """Test consecutive loss tracking."""
        breaker = CircuitBreaker(max_consecutive_loss=3)
        
        assert breaker.check_consecutive_losses() is True
        
        # Record 3 losses
        breaker.record_loss()
        breaker.record_loss()
        breaker.record_loss()
        
        assert breaker.check_consecutive_losses() is False
    
    def test_exposure_check(self):
        """Test exposure check."""
        breaker = CircuitBreaker(max_exposure=10000)
        
        assert breaker.check_exposure(5000) is True
        assert breaker.check_exposure(15000) is False
    
    def test_circuit_state(self):
        """Test circuit open/close state."""
        breaker = CircuitBreaker()
        
        assert breaker.is_open() is False
        
        breaker.open_circuit()
        assert breaker.is_open() is True
        
        breaker.close_circuit()
        assert breaker.is_open() is False


class TestArbitrageEngine:
    """Tests for ArbitrageEngine."""
    
    def test_create_engine(self):
        """Test engine creation."""
        engine = create_arbitrage_engine()
        assert engine is not None
    
    def test_fee_calculator_factory(self):
        """Test fee calculator factory."""
        calculator = create_fee_calculator()
        assert isinstance(calculator, FeeCalculator)
    
    def test_slippage_estimator_factory(self):
        """Test slippage estimator factory."""
        estimator = create_slippage_estimator()
        assert isinstance(estimator, SlippageEstimator)
    
    def test_execution_wrapper_factory(self):
        """Test execution wrapper factory."""
        engine = create_arbitrage_engine()
        wrapper = create_execution_wrapper(engine)
        assert isinstance(wrapper, AtomicExecutionWrapper)


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
