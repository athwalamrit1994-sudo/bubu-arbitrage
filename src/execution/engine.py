"""Execution Engine for Arbitrage System v2.0."""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum, auto
from typing import Dict, List, Optional, Tuple, Callable, Any
from uuid import uuid4

from src.execution.orderbook import AggregatedBook
from src.execution.arb_detector import ArbOpportunity
from src.exchanges.abstract_exchange import (
    AbstractExchange, Order, OrderSide, OrderType, OrderStatus
)


class ExecutionMode(Enum):
    """Execution mode."""
    DRY_RUN = auto()
    PAPER_TRADING = auto()
    LIVE_TRADING = auto()


class ExecutionStatus(Enum):
    """Execution status."""
    PENDING = auto()
    IN_PROGRESS = auto()
    COMPLETED = auto()
    FAILED = auto()
    CANCELLED = auto()
    PARTIAL = auto()


@dataclass
class ExecutionPlan:
    """Execution plan for an arbitrage opportunity."""
    id: str
    opportunity_id: str
    buy_exchange: str
    sell_exchange: str
    market: str
    buy_order_id: Optional[str] = None
    sell_order_id: Optional[str] = None
    status: ExecutionStatus = ExecutionStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@dataclass
class ExecutionResult:
    """Result of trade execution."""
    plan_id: str
    success: bool
    buy_order: Optional[Order] = None
    sell_order: Optional[Order] = None
    actual_profit: Decimal = Decimal("0")
    slippage: Decimal = Decimal("0")
    errors: List[str] = field(default_factory=list)
    execution_time_ms: int = 0


class ExecutionEngine:
    """Arbitrage execution engine."""
    
    def __init__(self, mode: ExecutionMode = ExecutionMode.DRY_RUN):
        self.mode = mode
        self.logger = logging.getLogger("execution_engine")
        self._exchanges: Dict[str, AbstractExchange] = {}
        self._active_plans: Dict[str, ExecutionPlan] = {}
        self._completed_plans: List[ExecutionPlan] = []
        self._results: List[ExecutionResult] = []
        self._max_history = 1000
        self._running = False
        
        # Callbacks
        self._pre_execution_hooks: List[Callable[[ExecutionPlan], bool]] = []
        self._post_execution_hooks: List[Callable[[ExecutionPlan, ExecutionResult], None]] = []
        
        # Circuit breaker
        self._consecutive_failures = 0
        self._max_consecutive_failures = 3
        self._circuit_open = False
    
    def register_exchange(self, name: str, exchange: AbstractExchange) -> None:
        """Register an exchange for execution."""
        self._exchanges[name] = exchange
        self.logger.info(f"Registered exchange: {name}")
    
    def add_pre_execution_hook(self, hook: Callable[[ExecutionPlan], bool]) -> None:
        """Add hook called before execution (return False to cancel)."""
        self._pre_execution_hooks.append(hook)
    
    def add_post_execution_hook(self, hook: Callable[[ExecutionPlan, ExecutionResult], None]) -> None:
        """Add hook called after execution."""
        self._post_execution_hooks.append(hook)
    
    async def execute_opportunity(
        self,
        opportunity: ArbOpportunity,
        size: Optional[Decimal] = None
    ) -> ExecutionResult:
        """Execute a single arbitrage opportunity."""
        # Check circuit breaker
        if self._circuit_open:
            self.logger.error("Circuit breaker open - execution blocked")
            return ExecutionResult(
                plan_id="",
                success=False,
                errors=["Circuit breaker open"]
            )
        
        # Create execution plan
        plan = ExecutionPlan(
            id=str(uuid4()),
            opportunity_id=opportunity.id,
            buy_exchange=opportunity.buy_exchange,
            sell_exchange=opportunity.sell_exchange,
            market=opportunity.market
        )
        self._active_plans[plan.id] = plan
        
        # Get exchanges
        buy_exchange = self._exchanges.get(opportunity.buy_exchange)
        sell_exchange = self._exchanges.get(opportunity.sell_exchange)
        
        if not buy_exchange or not sell_exchange:
            error = "Exchange not registered"
            self.logger.error(error)
            return await self._fail_plan(plan, error)
        
        # Run pre-execution hooks
        for hook in self._pre_execution_hooks:
            if not hook(plan):
                return await self._cancel_plan(plan, "Pre-execution hook rejected")
        
        # Execute based on mode
        start_time = datetime.utcnow()
        plan.status = ExecutionStatus.IN_PROGRESS
        plan.started_at = start_time
        
        try:
            if self.mode == ExecutionMode.DRY_RUN:
                result = await self._dry_run_execute(plan, opportunity, size)
            elif self.mode == ExecutionMode.PAPER_TRADING:
                result = await self._paper_trade_execute(plan, opportunity, size)
            else:
                result = await self._live_execute(plan, opportunity, size, buy_exchange, sell_exchange)
            
            # Calculate execution time
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            result.execution_time_ms = execution_time
            
            # Update circuit breaker
            if result.success:
                self._consecutive_failures = 0
            else:
                self._consecutive_failures += 1
                if self._consecutive_failures >= self._max_consecutive_failures:
                    self._circuit_open = True
                    self.logger.critical(f"Circuit breaker opened after {self._consecutive_failures} failures")
            
            # Complete plan
            plan.status = ExecutionStatus.COMPLETED if result.success else ExecutionStatus.FAILED
            plan.completed_at = datetime.utcnow()
            self._completed_plans.append(plan)
            self._results.append(result)
            
            # Run post-execution hooks
            for hook in self._post_execution_hooks:
                try:
                    hook(plan, result)
                except Exception as e:
                    self.logger.error(f"Post-execution hook error: {e}")
            
            del self._active_plans[plan.id]
            self._trim_history()
            
            return result
            
        except Exception as e:
            return await self._fail_plan(plan, str(e))
    
    async def _dry_run_execute(
        self,
        plan: ExecutionPlan,
        opp: ArbOpportunity,
        size: Optional[Decimal]
    ) -> ExecutionResult:
        """Simulate execution without real orders."""
        self.logger.info(f"[DRY-RUN] Would execute: Buy {opp.buy_exchange} @ {opp.buy_price}, Sell {opp.sell_exchange} @ {opp.sell_price}")
        
        # Simulate some delay
        await asyncio.sleep(0.01)
        
        return ExecutionResult(
            plan_id=plan.id,
            success=True,
            actual_profit=opp.net_profit,
            slippage=Decimal("0")
        )
    
    async def _paper_trade_execute(
        self,
        plan: ExecutionPlan,
        opp: ArbOpportunity,
        size: Optional[Decimal]
    ) -> ExecutionResult:
        """Paper trading - record but don't execute."""
        self.logger.info(f"[PAPER] Executed: Buy {opp.buy_exchange} @ {opp.buy_price}, Sell {opp.sell_exchange} @ {opp.sell_price}")
        
        buy_order = Order(
            id=f"paper_buy_{uuid4()}",
            market=opp.market,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            size=size or opp.estimated_size,
            price=opp.buy_price,
            status=OrderStatus.FILLED
        )
        
        sell_order = Order(
            id=f"paper_sell_{uuid4()}",
            market=opp.market,
            side=OrderSide.SELL,
            order_type=OrderType.MARKET,
            size=size or opp.estimated_size,
            price=opp.sell_price,
            status=OrderStatus.FILLED
        )
        
        return ExecutionResult(
            plan_id=plan.id,
            success=True,
            buy_order=buy_order,
            sell_order=sell_order,
            actual_profit=opp.net_profit
        )
    
    async def _live_execute(
        self,
        plan: ExecutionPlan,
        opp: ArbOpportunity,
        size: Optional[Decimal],
        buy_exchange: AbstractExchange,
        sell_exchange: AbstractExchange
    ) -> ExecutionResult:
        """Live execution with real orders."""
        actual_size = size or opp.estimated_size
        
        errors = []
        
        # Place buy order
        try:
            buy_order = await buy_exchange.place_order(
                market=opp.market,
                side=OrderSide.BUY,
                size=actual_size,
                price=opp.buy_price,
                order_type=OrderType.LIMIT
            )
            plan.buy_order_id = buy_order.id
        except Exception as e:
            errors.append(f"Buy order failed: {e}")
            return ExecutionResult(plan_id=plan.id, success=False, errors=errors)
        
        # Place sell order
        try:
            sell_order = await sell_exchange.place_order(
                market=opp.market,
                side=OrderSide.SELL,
                size=actual_size,
                price=opp.sell_price,
                order_type=OrderType.LIMIT
            )
            plan.sell_order_id = sell_order.id
        except Exception as e:
            errors.append(f"Sell order failed: {e}")
            # Attempt to cancel buy order
            try:
                await buy_exchange.cancel_order(buy_order.id, opp.market)
            except:
                pass
            return ExecutionResult(plan_id=plan.id, success=False, errors=errors)
        
        # Wait for fills (simplified)
        await asyncio.sleep(0.1)
        
        # Calculate actual profit
        actual_profit = Decimal("0")
        if buy_order and sell_order:
            actual_profit = (sell_order.price or opp.sell_price - buy_order.price or opp.buy_price) * actual_size
        
        return ExecutionResult(
            plan_id=plan.id,
            success=len(errors) == 0,
            buy_order=buy_order,
            sell_order=sell_order,
            actual_profit=actual_profit,
            errors=errors
        )
    
    async def _fail_plan(self, plan: ExecutionPlan, error: str) -> ExecutionResult:
        """Mark plan as failed."""
        plan.status = ExecutionStatus.FAILED
        plan.completed_at = datetime.utcnow()
        self._consecutive_failures += 1
        self.logger.error(f"Plan {plan.id} failed: {error}")
        return ExecutionResult(
            plan_id=plan.id,
            success=False,
            errors=[error]
        )
    
    async def _cancel_plan(self, plan: ExecutionPlan, reason: str) -> ExecutionResult:
        """Mark plan as cancelled."""
        plan.status = ExecutionStatus.CANCELLED
        plan.completed_at = datetime.utcnow()
        self.logger.info(f"Plan {plan.id} cancelled: {reason}")
        return ExecutionResult(
            plan_id=plan.id,
            success=False,
            errors=[reason]
        )
    
    def _trim_history(self) -> None:
        """Trim history to max size."""
        if len(self._completed_plans) > self._max_history:
            self._completed_plans = self._completed_plans[-self._max_history:]
        if len(self._results) > self._max_history:
            self._results = self._results[-self._max_history:]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get execution statistics."""
        total = len(self._results)
        successful = sum(1 for r in self._results if r.success)
        failed = total - successful
        
        total_profit = sum(r.actual_profit for r in self._results if r.success)
        avg_execution_time = sum(r.execution_time_ms for r in self._results) / max(total, 1)
        
        return {
            "mode": self.mode.name,
            "total_executions": total,
            "successful": successful,
            "failed": failed,
            "success_rate": successful / total if total > 0 else 0,
            "total_profit": total_profit,
            "avg_execution_time_ms": avg_execution_time,
            "circuit_breaker_open": self._circuit_open,
            "active_plans": len(self._active_plans),
            "consecutive_failures": self._consecutive_failures
        }
    
    def reset_circuit_breaker(self) -> None:
        """Reset circuit breaker."""
        self._circuit_open = False
        self._consecutive_failures = 0
        self.logger.info("Circuit breaker reset")
