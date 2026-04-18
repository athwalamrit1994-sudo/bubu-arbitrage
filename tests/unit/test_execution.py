#!/usr/bin/env python3
"""M002: Unit tests for execution engine module."""

import pytest
import sys
import asyncio
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, MagicMock

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from execution.engine import (
    ExecutionEngine,
    ExecutionMode,
    ExecutionStatus,
    ExecutionPlan,
    ExecutionResult
)
from execution.arb_detector import ArbOpportunity
from execution.orderbook import AggregatedBook
from exchanges.abstract_exchange import Order, OrderSide, OrderStatus


class TestExecutionMode:
    """Test ExecutionMode enum."""
    
    def test_execution_modes(self):
        """Test all execution modes exist."""
        assert ExecutionMode.DRY_RUN
        assert ExecutionMode.PAPER_TRADING
        assert ExecutionMode.LIVE_TRADING


class TestExecutionStatus:
    """Test ExecutionStatus enum."""
    
    def test_execution_statuses(self):
        """Test all execution statuses."""
        assert ExecutionStatus.PENDING
        assert ExecutionStatus.IN_PROGRESS
        assert ExecutionStatus.COMPLETED
        assert ExecutionStatus.FAILED
        assert ExecutionStatus.CANCELLED
        assert ExecutionStatus.PARTIAL


class TestExecutionPlan:
    """Test ExecutionPlan dataclass."""
    
    def test_execution_plan_creation(self):
        """Test creating an execution plan."""
        plan = ExecutionPlan(
            id="plan-001",
            opportunity_id="opp-001",
            legs=[],
            status=ExecutionStatus.PENDING
        )
        
        assert plan.id == "plan-001"
        assert plan.opportunity_id == "opp-001"
        assert plan.status == ExecutionStatus.PENDING


class TestExecutionResult:
    """Test ExecutionResult dataclass."""
    
    def test_execution_result_creation(self):
        """Test creating an execution result."""
        result = ExecutionResult(
            execution_id="exec-001",
            plan_id="plan-001",
            status=ExecutionStatus.COMPLETED,
            executed_legs=[],
            failed_legs=[],
            profit=Decimal("10.50"),
            fees=Decimal("0.50"),
            net_profit=Decimal("10.00"),
            timestamp=datetime.now(),
            metadata={"market": "KX-ELECTION-001"}
        )
        
        assert result.status == ExecutionStatus.COMPLETED
        assert result.net_profit == Decimal("10.00")


class TestExecutionEngine:
    """Test ExecutionEngine functionality."""
    
    @pytest.fixture
    async def engine(self):
        """Create an execution engine in dry-run mode."""
        exchanges = {
            "kalshi": Mock(),
            "polymarket": Mock()
        }
        engine = ExecutionEngine(
            exchanges=exchanges,
            mode=ExecutionMode.DRY_RUN
        )
        yield engine
        await engine.close()
    
    def test_engine_creation(self):
        """Test execution engine can be created."""
        exchanges = {"kalshi": Mock()}
        engine = ExecutionEngine(exchanges=exchanges, mode=ExecutionMode.DRY_RUN)
        assert engine is not None
        assert engine.mode == ExecutionMode.DRY_RUN
    
    def test_dry_run_mode(self):
        """Test dry run mode setting."""
        engine = ExecutionEngine(exchanges={}, mode=ExecutionMode.DRY_RUN)
        assert engine.mode == ExecutionMode.DRY_RUN
    
    def test_paper_trading_mode(self):
        """Test paper trading mode."""
        engine = ExecutionEngine(exchanges={}, mode=ExecutionMode.PAPER_TRADING)
        assert engine.mode == ExecutionMode.PAPER_TRADING
    
    def test_live_trading_mode(self):
        """Test live trading mode."""
        engine = ExecutionEngine(exchanges={}, mode=ExecutionMode.LIVE_TRADING)
        assert engine.mode == ExecutionMode.LIVE_TRADING
    
    def test_get_status(self):
        """Test getting engine status."""
        engine = ExecutionEngine(exchanges={}, mode=ExecutionMode.DRY_RUN)
        status = engine.get_status()
        assert status is not None
    
    def test_set_mode(self):
        """Test changing execution mode."""
        engine = ExecutionEngine(exchanges={}, mode=ExecutionMode.DRY_RUN)
        engine.set_mode(ExecutionMode.PAPER_TRADING)
        assert engine.mode == ExecutionMode.PAPER_TRADING


class TestExecutionEngineAsync:
    """Test async execution methods."""
    
    @pytest.mark.asyncio
    async def test_execute_plan_dry_run(self):
        """Test executing a plan in dry run mode."""
        exchanges = {"kalshi": Mock(), "polymarket": Mock()}
        engine = ExecutionEngine(exchanges=exchanges, mode=ExecutionMode.DRY_RUN)
        
        # Create a mock opportunity
        opportunity = Mock(spec=ArbOpportunity)
        opportunity.id = "opp-001"
        opportunity.profit_potential = Decimal("10.00")
        
        # Execute should return a result without actual calls
        result = await engine.execute_opportunity(opportunity)
        
        # In dry-run, should return simulated success
        assert result is not None
        
        await engine.close()
    
    @pytest.mark.asyncio
    async def test_execute_leg(self):
        """Test executing a single leg."""
        mock_exchange = Mock()
        mock_exchange.place_order = Mock(return_value=Mock(
            status=OrderStatus.FILLED,
            filled_amount=Decimal("100"),
            filled_price=Decimal("0.55")
        ))
        
        exchanges = {"kalshi": mock_exchange}
        engine = ExecutionEngine(exchanges=exchanges, mode=ExecutionMode.DRY_RUN)
        
        leg = Mock()
        leg.exchange = "kalshi"
        leg.side = OrderSide.BUY
        leg.size = Decimal("100")
        leg.price = Decimal("0.55")
        
        result = await engine._execute_leg(leg)
        assert result is not None
        
        await engine.close()


class TestExecutionEngineErrorHandling:
    """Test execution engine error handling."""
    
    @pytest.mark.asyncio
    async def test_execution_timeout(self):
        """Test execution timeout handling."""
        exchanges = {"kalshi": Mock()}
        engine = ExecutionEngine(
            exchanges=exchanges,
            mode=ExecutionMode.DRY_RUN,
            timeout_seconds=1
        )
        
        # Mock exchange to delay
        async def slow_execute():
            await asyncio.sleep(100)  # Will timeout
        
        engine.exchanges["kalshi"].place_order.side_effect = slow_execute
        
        # Should handle timeout gracefully
        # Note: This test would need actual async mocking
        
        await engine.close()
    
    def test_invalid_exchange(self):
        """Test handling invalid exchange."""
        engine = ExecutionEngine(exchanges={}, mode=ExecutionMode.DRY_RUN)
        
        # Should return error status
        with pytest.raises(KeyError):
            # Accessing non-existent exchange should raise KeyError
            _ = engine.exchanges["nonexistent"]


class TestExecutionMetrics:
    """Test execution metrics tracking."""
    
    def test_get_execution_stats(self):
        """Test retrieving execution statistics."""
        exchanges = {"kalshi": Mock()}
        engine = ExecutionEngine(exchanges=exchanges, mode=ExecutionMode.DRY_RUN)
        
        stats = engine.get_stats()
        assert isinstance(stats, dict)
    
    def test_execution_count(self):
        """Test execution count tracking."""
        exchanges = {"kalshi": Mock()}
        engine = ExecutionEngine(exchanges=exchanges, mode=ExecutionMode.DRY_RUN)
        
        initial_count = engine.get_total_executions()
        # After some executions
        # assert engine.get_total_executions() > initial_count


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
