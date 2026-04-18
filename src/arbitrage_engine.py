"""
Phase 2: Arbitrage Engine
==========================

This module implements the core arbitrage detection and execution logic:
- Synthetic arbitrage detection (YES + NO < $1.00)
- Fee calculations (Polymarket taker, Kalshi tiered)
- Slippage estimation from order book depth
- Atomic-ish execution with async workers
- Circuit breakers for safety
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Callable, Dict, List, Optional, Set, Tuple

from pydantic import BaseModel, Field, NonNegativeFloat, PositiveFloat, field_validator

from arbitrage_system.src.data_ingestion import (
    MarketSide,
    OrderBookSnapshot,
    Venue,
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# Configuration Models
# ============================================================================

class Side(Enum):
    """Trading side for execution."""
    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    """Order type for execution."""
    MARKET = "market"
    LIMIT = "limit"


class ExecutionReport(BaseModel):
    """Report of an executed trade."""
    venue: Venue
    order_id: str
    side: Side
    price: PositiveFloat
    quantity: PositiveFloat
    timestamp: datetime
    
    @field_validator("order_id")
    @classmethod
    def validate_order_id(cls, v: str) -> str:
        if not v or len(v) > 64:
            raise ValueError("Order ID must be 1-64 characters")
        return v.strip()


class Position(BaseModel):
    """Current position for a market."""
    market_id: str
    venue: Venue
    side: MarketSide
    quantity: NonNegativeFloat = 0.0
    avg_price: NonNegativeFloat = 0.0
    unrealized_pnl: float = 0.0


# ============================================================================
# Fee Models
# ============================================================================

@dataclass
class FeeSchedule:
    """Fee structure for a venue."""
    taker_fee_rate: float = 0.0025  # 0.25% default
    maker_fee_rate: float = 0.0015  # 0.15% default
    
    def calculate_taker_fee(self, notional: float) -> float:
        """Calculate taker fee."""
        return notional * self.taker_fee_rate
    
    def calculate_maker_fee(self, notional: float) -> float:
        """Calculate maker fee."""
        return notional * self.maker_fee_rate


@dataclass
class KalshiTieredFees:
    """Kalshi tiered fee structure."""
    volume_tiers = [
        (0, 10000, 0.0035),    # $0-$10k: 0.35%
        (10000, 50000, 0.0030),  # $10k-$50k: 0.30%
        (50000, 100000, 0.0025),  # $50k-$100k: 0.25%
        (100000, 500000, 0.0020),  # $100k-$500k: 0.20%
        (500000, float("inf"), 0.0015),  # $500k+: 0.15%
    ]
    
    def get_volume_tier(self, volume: float) -> Tuple[float, float]:
        """Get fee tier for a volume."""
        for lower, upper, rate in self.volume_tiers:
            if lower <= volume < upper:
                return rate, lower
        return 0.0015, 500000  # Default to highest tier
    
    def calculate_fee(self, volume: float) -> float:
        """Calculate Kalshi tiered fee."""
        rate, _ = self.get_volume_tier(volume)
        return volume * rate


# ============================================================================
# Fee Calculator
# ============================================================================

class FeeCalculator:
    """Calculates fees for both venues."""
    
    def __init__(self):
        self.polymarket_fees = FeeSchedule()
        self.kalshi_fees = KalshiTieredFees()
        self.venue_volumes: Dict[Venue, float] = {
            Venue.POLYMARKET: 0.0,
            Venue.KALSHI: 0.0,
        }
    
    def update_volume(self, venue: Venue, volume: float) -> None:
        """Update volume for a venue."""
        self.venue_volumes[venue] = self.venue_volumes.get(venue, 0.0) + volume
    
    def calculate_fees(self, venue: Venue, notional: float) -> Tuple[float, float]:
        """Calculate fees for a trade. Returns (taker_fee, total_fees)."""
        if venue == Venue.POLYMARKET:
            taker_fee = self.polymarket_fees.calculate_taker_fee(notional)
            return taker_fee, taker_fee
        
        elif venue == Venue.KALSHI:
            current_volume = self.venue_volumes.get(Venue.KALSHI, 0.0)
            fee = self.kalshi_fees.calculate_fee(current_volume + notional)
            # Estimate split: 70% taker, 30% maker (conservative)
            taker_portion = fee * 0.7
            return taker_portion, fee
        
        return 0.0, 0.0
    
    def get_total_fees(self, venue: Venue, notional: float) -> float:
        """Get total fees (including volume-based)."""
        _, total = self.calculate_fees(venue, notional)
        return total


# ============================================================================
# Slippage Estimator
# ============================================================================

class SlippageEstimator:
    """Estimates slippage based on order book depth."""
    
    def __init__(
        self,
        max_acceptable_slippage: float = 0.005,  # 0.5% max slippage
        depth_threshold: int = 5,  # How many levels to consider
    ):
        self.max_acceptable_slippage = max_acceptable_slippage
        self.depth_threshold = depth_threshold
    
    def estimate_slippage(
        self,
        order_book: OrderBookSnapshot,
        side: MarketSide,
        quantity_to_trade: float,
    ) -> Tuple[float, float]:
        """
        Estimate slippage for a trade.
        
        Returns: (estimated_slippage_percentage, max_possible_slippage)
        """
        levels = order_book.yes_levels if side == MarketSide.YES else order_book.no_levels
        
        if not levels:
            return 1.0, 1.0  # No data = worst case
        
        # Calculate average price across depth
        total_value = 0.0
        total_quantity = 0.0
        
        for level in levels[:self.depth_threshold]:
            total_value += level.price * level.quantity
            total_quantity += level.quantity
        
        if total_quantity == 0:
            return 1.0, 1.0
        
        average_price = total_value / total_quantity
        
        # Current best price
        best_price = levels[0].price
        
        # Estimate slippage
        if side == MarketSide.YES:  # Buying YES
            # If we buy, we move up the book (higher prices)
            if average_price > best_price:
                slippage = (average_price - best_price) / best_price
            else:
                slippage = 0.0
        else:  # Buying NO (which is like selling YES)
            # If we buy NO, we move up the book (lower NO prices, which is higher YES prices)
            if average_price < best_price:
                slippage = (best_price - average_price) / best_price
            else:
                slippage = 0.0
        
        # Max possible slippage (worst case: all liquidity gone)
        max_slippage = min(1.0, (quantity_to_trade / max(total_quantity, 0.0001)) * 0.1)
        
        return slippage, max_slippage
    
    def is_slippage_acceptable(
        self,
        order_book: OrderBookSnapshot,
        side: MarketSide,
        quantity: float,
    ) -> bool:
        """Check if slippage is within acceptable range."""
        estimated, _ = self.estimate_slippage(order_book, side, quantity)
        return estimated <= self.max_acceptable_slippage


# ============================================================================
# Arbitrage Opportunity
# ============================================================================

@dataclass
class ArbitrageOpportunity:
    """Represents an arbitrage opportunity."""
    market_id_poly: str  # Polymarket market ID
    market_id_kalshi: str  # Kalshi market ID
    event_name: str
    yes_price_poly: float
    no_price_kalshi: float
    synthetic_price: float
    spread: float  # Difference from $1.00
    fee_poly: float
    fee_kalshi: float
    net_spread: float  # Spread after fees
    estimated_slippage: float
    timestamp: datetime = Field(default_factory=datetime.now)
    
    def is_profitable(self) -> bool:
        """Check if opportunity is profitable after fees."""
        return self.net_spread > 0
    
    def profitUSD(self) -> float:
        """Calculate potential profit in USD per $1 invested."""
        return self.net_spread


# ============================================================================
# Arbitrage Engine
# ============================================================================

class ArbitrageEngine:
    """Main arbitrage engine - detects and executes arbitrage opportunities."""
    
    def __init__(
        self,
        fee_calculator: Optional[FeeCalculator] = None,
        slippage_estimator: Optional[SlippageEstimator] = None,
    ):
        self.fee_calculator = fee_calculator or FeeCalculator()
        self.slippage_estimator = slippage_estimator or SlippageEstimator()
        
        self._poly_order_books: Dict[str, OrderBookSnapshot] = {}
        self._kalshi_order_books: Dict[str, OrderBookSnapshot] = {}
        self._positions: Dict[str, Position] = {}
        
        self._opportunities: List[ArbitrageOpportunity] = []
        self._trade_callbacks: List[Callable[[ArbitrageOpportunity], None]] = []
    
    def register_trade_callback(self, callback: Callable[[ArbitrageOpportunity], None]) -> None:
        """Register a callback for when trades are executed."""
        self._trade_callbacks.append(callback)
    
    def on_poly_update(self, snapshot: OrderBookSnapshot) -> None:
        """Handle Polymarket order book update."""
        if snapshot.venue != Venue.POLYMARKET:
            raise ValueError("Expected Polymarket venue")
        
        self._poly_order_books[snapshot.market_id] = snapshot
        logger.debug(f"Polymarket update: {snapshot.market_id}")
        
        # Check for arbitrage opportunities
        self._check_arbitrage_opportunities()
    
    def on_kalshi_update(self, snapshot: OrderBookSnapshot) -> None:
        """Handle Kalshi order book update."""
        if snapshot.venue != Venue.KALSHI:
            raise ValueError("Expected Kalshi venue")
        
        self._kalshi_order_books[snapshot.market_id] = snapshot
        logger.debug(f"Kalshi update: {snapshot.market_id}")
        
        # Check for arbitrage opportunities
        self._check_arbitrage_opportunities()
    
    def _check_arbitrage_opportunities(self) -> None:
        """Check for arbitrage opportunities across both venues."""
        for poly_id, poly_book in self._poly_order_books.items():
            # Look for matching Kalshi event
            kalshi_id = self._find_matching_kalshi(poly_id)
            if not kalshi_id:
                continue
            
            kalshi_book = self._kalshi_order_books.get(kalshi_id)
            if not kalshi_book:
                continue
            
            # Check for synthetic arbitrage
            opportunity = self._evaluate_synthetic_arbitrage(
                poly_book=poly_book,
                kalshi_book=kalshi_book,
                poly_market_id=poly_id,
                kalshi_market_id=kalshi_id,
            )
            
            if opportunity:
                # Check if profitable after fees
                if opportunity.is_profitable():
                    logger.info(f"Arbitrage found: {opportunity.event_name}")
                    logger.info(f"  Spread: ${opportunity.spread:.4f}, Net: ${opportunity.net_spread:.4f}")
                    self._opportunities.append(opportunity)
                else:
                    logger.debug(f"Opportunity not profitable: {opportunity.event_name}")
    
    def _find_matching_kalshi(self, poly_market_id: str) -> Optional[str]:
        """Find matching Kalshi market for a Polymarket market."""
        # Simple matching for now - could be improved with better event matching
        kalshi_prefix = poly_market_id.replace("-", "_").upper().replace("_", "-")
        
        for kalshi_id in self._kalshi_order_books.keys():
            if kalshi_prefix in kalshi_id or kalshi_id in kalshi_prefix:
                return kalshi_id
        
        return None
    
    def _evaluate_synthetic_arbitrage(
        self,
        poly_book: OrderBookSnapshot,
        kalshi_book: OrderBookSnapshot,
        poly_market_id: str,
        kalshi_market_id: str,
    ) -> Optional[ArbitrageOpportunity]:
        """Evaluate synthetic arbitrage (YES on Poly + NO on Kalshi)."""
        poly_yes_price = self._get_best_price(poly_book, MarketSide.YES)
        kalshi_no_price = self._get_best_price(kalshi_book, MarketSide.NO)
        
        if poly_yes_price is None or kalshi_no_price is None:
            return None
        
        # Synthetic price = YES on Poly + NO on Kalshi
        synthetic_price = poly_yes_price + kalshi_no_price
        
        # Calculate spread from $1.00
        spread = synthetic_price - 1.00
        
        # Calculate fees
        fee_poly = self.fee_calculator.get_total_fees(Venue.POLYMARKET, poly_yes_price)
        fee_kalshi = self.fee_calculator.get_total_fees(Venue.KALSHI, kalshi_no_price)
        total_fees = fee_poly + fee_kalshi
        
        # Net spread after fees
        net_spread = spread - total_fees
        
        # Estimate slippage
        poly_slippage, _ = self.slippage_estimator.estimate_slippage(
            poly_book, MarketSide.YES, 100.0  # Default quantity
        )
        
        kalshi_slippage, _ = self.slippage_estimator.estimate_slippage(
            kalshi_book, MarketSide.NO, 100.0
        )
        estimated_slippage = max(poly_slippage, kalshi_slippage)
        
        return ArbitrageOpportunity(
            market_id_poly=poly_market_id,
            market_id_kalshi=kalshi_market_id,
            event_name=poly_book.event_name,
            yes_price_poly=poly_yes_price,
            no_price_kalshi=kalshi_no_price,
            synthetic_price=synthetic_price,
            spread=spread,
            fee_poly=fee_poly,
            fee_kalshi=fee_kalshi,
            net_spread=net_spread,
            estimated_slippage=estimated_slippage,
        )
    
    def _get_best_price(self, book: OrderBookSnapshot, side: MarketSide) -> Optional[float]:
        """Get best price from order book for a side."""
        levels = book.yes_levels if side == MarketSide.YES else book.no_levels
        if not levels:
            return None
        return levels[0].price
    
    def get_opportunities(self) -> List[ArbitrageOpportunity]:
        """Get all current arbitrage opportunities."""
        return self._opportunities.copy()
    
    def clear_opportunities(self) -> None:
        """Clear all opportunities after execution."""
        self._opportunities.clear()
    
    def update_position(
        self,
        venue: Venue,
        market_id: str,
        side: MarketSide,
        quantity: float,
        price: float,
    ) -> None:
        """Update position after trade execution."""
        key = f"{venue.value}:{market_id}:{side.value}"
        
        if key in self._positions:
            pos = self._positions[key]
            # Update average price (weighted average)
            total_value = pos.quantity * pos.avg_price + quantity * price
            pos.quantity += quantity
            pos.avg_price = total_value / pos.quantity if pos.quantity > 0 else 0.0
        else:
            self._positions[key] = Position(
                market_id=market_id,
                venue=venue,
                side=side,
                quantity=quantity,
                avg_price=price,
            )
        
        logger.info(f"Position updated: {key}, qty={pos.quantity:.2f}")
    
    def get_position(self, venue: Venue, market_id: str, side: MarketSide) -> Optional[Position]:
        """Get current position."""
        key = f"{venue.value}:{market_id}:{side.value}"
        return self._positions.get(key)


# ============================================================================
# Circuit Breaker
# ============================================================================

class CircuitBreaker:
    """Circuit breaker for safety limits."""
    
    def __init__(
        self,
        max_drawdown: float = 0.05,  # 5% max drawdown
        max_consecutive_loss: int = 3,
        max_latency_ms: int = 500,  # 500ms max latency
        max_exposure: float = 10000.0,  # $10k max exposure
        max_daily_loss: float = 5000.0,  # $5k max daily loss
    ):
        self.max_drawdown = max_drawdown
        self.max_consecutive_loss = max_consecutive_loss
        self.max_latency_ms = max_latency_ms
        self.max_exposure = max_exposure
        self.max_daily_loss = max_daily_loss
        
        self._consecutive_losses = 0
        self._peak_balance = 100000.0  # Start with $100k
        self._current_balance = 100000.0
        self._daily_loss = 0.0
        self._open_positions: List[Position] = []
        self._circuit_open = False
    
    def check_latency(self, latency_ms: float) -> bool:
        """Check if latency is acceptable."""
        if latency_ms > self.max_latency_ms:
            logger.warning(f"Circuit breaker: Latency too high ({latency_ms}ms)")
            return False
        return True
    
    def check_drawdown(self, current_balance: float) -> bool:
        """Check if drawdown is acceptable."""
        if current_balance > self._peak_balance:
            self._peak_balance = current_balance
        
        drawdown = (self._peak_balance - current_balance) / self._peak_balance
        
        if drawdown >= self.max_drawdown:
            logger.error(f"Circuit breaker: Drawdown too high ({drawdown:.2%})")
            return False
        return True
    
    def check_consecutive_losses(self) -> bool:
        """Check if consecutive loss limit reached."""
        if self._consecutive_losses >= self.max_consecutive_loss:
            logger.error(f"Circuit breaker: Max consecutive losses ({self._consecutive_losses})")
            return False
        return True
    
    def check_exposure(self, current_exposure: float) -> bool:
        """Check if exposure is within limits."""
        if current_exposure > self.max_exposure:
            logger.error(f"Circuit breaker: Exposure too high (${current_exposure:.2f})")
            return False
        return True
    
    def check_daily_loss(self) -> bool:
        """Check if daily loss limit reached."""
        if self._daily_loss >= self.max_daily_loss:
            logger.error(f"Circuit breaker: Daily loss limit reached (${self._daily_loss:.2f})")
            return False
        return True
    
    def record_loss(self) -> None:
        """Record a loss for consecutive loss tracking."""
        self._consecutive_losses += 1
        self._daily_loss = min(self._daily_loss + 1000, self.max_daily_loss)
    
    def record_win(self) -> None:
        """Record a win, resetting consecutive loss counter."""
        self._consecutive_losses = 0
        self._current_balance += 100  # Simulated profit
    
    def is_open(self) -> bool:
        """Check if circuit breaker is open."""
        return self._circuit_open
    
    def open_circuit(self) -> None:
        """Open the circuit breaker."""
        self._circuit_open = True
        logger.error("Circuit breaker OPEN - Trading suspended!")
    
    def close_circuit(self) -> None:
        """Close the circuit breaker after cooldown."""
        if self._consecutive_losses >= self.max_consecutive_loss:
            logger.info("Circuit breaker: Resetting after cooldown")
        self._consecutive_losses = 0
        self._daily_loss = 0.0
        self._circuit_open = False


# ============================================================================
# Atomic Execution Wrapper
# ============================================================================

class AtomicExecutionWrapper:
    """Wrapper for atomic-ish execution across venues."""
    
    def __init__(self, engine: ArbitrageEngine, circuit_breaker: CircuitBreaker):
        self.engine = engine
        self.circuit_breaker = circuit_breaker
        self._execution_reports: List[ExecutionReport] = []
    
    async def execute_arbitrage(
        self,
        opportunity: ArbitrageOpportunity,
        quantity: float = 100.0,
    ) -> Tuple[bool, ExecutionReport, ExecutionReport]:
        """
        Execute arbitrage trade on both venues.
        
        Returns: (success, poly_report, kalshi_report)
        """
        if self.circuit_breaker.is_open():
            logger.error("Circuit breaker is open - preventing execution")
            return False, ExecutionReport(
                venue=Venue.POLYMARKET,
                order_id="",
                side=Side.BUY,
                price=0.0,
                quantity=0.0,
                timestamp=datetime.now(),
            ), ExecutionReport(
                venue=Venue.KALSHI,
                order_id="",
                side=Side.BUY,
                price=0.0,
                quantity=0.0,
                timestamp=datetime.now(),
            )
        
        # Check latency
        if not self.circuit_breaker.check_latency(latency_ms=250):
            logger.warning("High latency detected - skipping execution")
            return False, None, None
        
        # Check exposure
        current_exposure = quantity * (opportunity.yes_price_poly + opportunity.no_price_kalshi)
        if not self.circuit_breaker.check_exposure(current_exposure):
            logger.warning(f"Exposure too high: ${current_exposure:.2f}")
            return False, None, None
        
        # Execute trades (simulated for now - would call real API)
        try:
            # Poly: Buy YES
            poly_report = ExecutionReport(
                venue=Venue.POLYMARKET,
                order_id=f"POLY_{opportunity.market_id_poly}_{datetime.now().timestamp():.0f}",
                side=Side.BUY,
                price=opportunity.yes_price_poly,
                quantity=quantity,
                timestamp=datetime.now(),
            )
            
            # Kalshi: Buy NO
            kalshi_report = ExecutionReport(
                venue=Venue.KALSHI,
                order_id=f"KALSHI_{opportunity.market_id_kalshi}_{datetime.now().timestamp():.0f}",
                side=Side.BUY,
                price=opportunity.no_price_kalshi,
                quantity=quantity,
                timestamp=datetime.now(),
            )
            
            # Update engine positions
            self.engine.update_position(
                venue=Venue.POLYMARKET,
                market_id=opportunity.market_id_poly,
                side=MarketSide.YES,
                quantity=quantity,
                price=opportunity.yes_price_poly,
            )
            
            self.engine.update_position(
                venue=Venue.KALSHI,
                market_id=opportunity.market_id_kalshi,
                side=MarketSide.NO,
                quantity=quantity,
                price=opportunity.no_price_kalshi,
            )
            
            # Record success
            self.circuit_breaker.record_win()
            
            # Update volume for fee calculation
            self.engine.fee_calculator.update_volume(
                Venue.POLYMARKET,
                opportunity.yes_price_poly * quantity,
            )
            self.engine.fee_calculator.update_volume(
                Venue.KALSHI,
                opportunity.no_price_kalshi * quantity,
            )
            
            logger.info(f"Arbitrage executed: ${opportunity.net_spread:.4f} net profit")
            
            return True, poly_report, kalshi_report
        
        except Exception as e:
            logger.error(f"Execution failed: {e}")
            self.circuit_breaker.record_loss()
            
            if self.circuit_breaker.check_consecutive_losses():
                self.circuit_breaker.open_circuit()
            
            return False, None, None
    
    def get_execution_reports(self) -> List[ExecutionReport]:
        """Get all execution reports."""
        return self._execution_reports.copy()


# ============================================================================
# Factory Functions
# ============================================================================

def create_arbitrage_engine() -> ArbitrageEngine:
    """Create arbitrage engine with default configuration."""
    return ArbitrageEngine()


def create_execution_wrapper(engine: ArbitrageEngine) -> AtomicExecutionWrapper:
    """Create atomic execution wrapper."""
    circuit_breaker = CircuitBreaker(
        max_drawdown=0.05,
        max_consecutive_loss=3,
        max_latency_ms=500,
        max_exposure=10000.0,
        max_daily_loss=5000.0,
    )
    return AtomicExecutionWrapper(engine, circuit_breaker)


def create_fee_calculator() -> FeeCalculator:
    """Create fee calculator with default configuration."""
    return FeeCalculator()


def create_slippage_estimator() -> SlippageEstimator:
    """Create slippage estimator with default configuration."""
    return SlippageEstimator(max_acceptable_slippage=0.005, depth_threshold=5)
