"""Arbitrage Detection Engine v2.0 for Arbitrage System."""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Tuple, Callable, Set
from collections import defaultdict
import threading

from src.execution.orderbook import AggregatedBook
from src.exchanges.abstract_exchange import AbstractExchange, OrderSide


@dataclass
class ArbOpportunity:
    """Detected arbitrage opportunity."""
    id: str
    timestamp: datetime
    market: str
    buy_exchange: str
    sell_exchange: str
    buy_price: Decimal
    sell_price: Decimal
    gross_spread: Decimal
    gross_spread_pct: Decimal
    estimated_size: Decimal
    buy_fee: Decimal
    sell_fee: Decimal
    net_profit: Decimal
    net_spread_pct: Decimal
    confidence: float = 0.5
    ttl_ms: int = 500


@dataclass
class DetectionConfig:
    """Arbitrage detection configuration."""
    min_gross_spread: Decimal = Decimal("0.002")
    min_net_spread: Decimal = Decimal("0.001")
    max_confidence: bool = True
    check_interval_ms: int = 100
    max_opportunities_per_second: int = 10
    min_trade_size: Decimal = Decimal("1")
    max_trade_size: Decimal = Decimal("10000")
    fee_buffer: Decimal = Decimal("0.0005")
    slippage_estimate: Decimal = Decimal("0.001")


class ArbDetector:
    """Real-time arbitrage opportunity detector."""
    
    def __init__(self, config: Optional[DetectionConfig] = None):
        self.config = config or DetectionConfig()
        self.logger = logging.getLogger("arb_detector")
        self._books: Dict[str, AggregatedBook] = {}
        self._lock = threading.RLock()
        self._exchanges: Dict[str, AbstractExchange] = {}
        self._opportunity_handlers: List[Callable[[ArbOpportunity], None]] = []
        self._stats_handlers: List[Callable[[Dict], None]] = []
        self._opportunities_found = 0
        self._opportunities_filtered = 0
        self._last_detection_time: Optional[datetime] = None
        self._running = False
        self._detection_task: Optional[asyncio.Task] = None
        self._recent_ops: Set[str] = set()
        self._op_history: List[ArbOpportunity] = []
        self._max_history = 1000
    
    def register_book(self, market: str, book: AggregatedBook) -> None:
        """Register aggregated order book for a market."""
        with self._lock:
            self._books[market] = book
            self.logger.info(f"Registered book for {market}")
    
    def register_exchange(self, name: str, exchange: AbstractExchange) -> None:
        """Register exchange adapter for fee calculations."""
        with self._lock:
            self._exchanges[name] = exchange
    
    def on_opportunity(self, handler: Callable[[ArbOpportunity], None]) -> Callable:
        """Register opportunity callback."""
        self._opportunity_handlers.append(handler)
        return handler
    
    def on_stats(self, handler: Callable[[Dict], None]) -> Callable:
        """Register stats callback."""
        self._stats_handlers.append(handler)
        return handler
    
    async def start(self) -> None:
        """Start detection loop."""
        if self._running:
            return
        self._running = True
        self.logger.info("Starting arbitrage detection...")
        self._detection_task = asyncio.create_task(self._detection_loop())
    
    async def stop(self) -> None:
        """Stop detection loop."""
        self._running = False
        if self._detection_task:
            self._detection_task.cancel()
            try:
                await self._detection_task
            except asyncio.CancelledError:
                pass
        self.logger.info("Stopped arbitrage detection")
    
    async def _detection_loop(self) -> None:
        """Main detection loop."""
        while self._running:
            start_time = datetime.utcnow()
            try:
                await self._detect_all()
            except Exception as e:
                self.logger.error(f"Detection error: {e}")
            elapsed = (datetime.utcnow() - start_time).total_seconds() * 1000
            sleep_ms = max(0, self.config.check_interval_ms - elapsed)
            await asyncio.sleep(sleep_ms / 1000)
    
    async def _detect_all(self) -> None:
        """Run detection on all registered markets."""
        with self._lock:
            books_snapshot = dict(self._books)
        for market, book in books_snapshot.items():
            await self._detect_market(market, book)
        self._last_detection_time = datetime.utcnow()
    
    async def _detect_market(self, market: str, book: AggregatedBook) -> None:
        """Detect opportunities in a single market."""
        bid_result = book.best_bid_overall()
        ask_result = book.best_ask_overall()
        
        if not bid_result or not ask_result:
            return
        
        buy_ex, ask_level = ask_result
        sell_ex, bid_level = bid_result
        
        if buy_ex == sell_ex:
            return
        
        buy_price = ask_level.price
        sell_price = bid_level.price
        spread = sell_price - buy_price
        
        if spread <= 0:
            return
        
        spread_pct = spread / buy_price if buy_price > 0 else Decimal('0')
        
        if spread_pct < self.config.min_gross_spread:
            self._opportunities_filtered += 1
            return
        
        buy_fee = self._calculate_fee(buy_ex, buy_price, ask_level.size)
        sell_fee = self._calculate_fee(sell_ex, sell_price, bid_level.size)
        
        max_size = min(ask_level.size, bid_level.size)
        estimated_size = max_size
        
        gross_profit = spread * estimated_size
        total_fees = buy_fee + sell_fee
        slippage = spread * self.config.slippage_estimate * estimated_size
        net_profit = gross_profit - total_fees - slippage
        
        if estimated_size > 0 and buy_price > 0:
            net_spread_pct = net_profit / (estimated_size * buy_price)
        else:
            net_spread_pct = Decimal('0')
        
        if net_spread_pct < self.config.min_net_spread:
            self._opportunities_filtered += 1
            return
        
        op_id = f"{market}_{buy_ex}_{sell_ex}_{datetime.utcnow().timestamp()}"
        
        if op_id in self._recent_ops:
            return
        
        opportunity = ArbOpportunity(
            id=op_id,
            timestamp=datetime.utcnow(),
            market=market,
            buy_exchange=buy_ex,
            sell_exchange=sell_ex,
            buy_price=buy_price,
            sell_price=sell_price,
            gross_spread=spread,
            gross_spread_pct=spread_pct,
            estimated_size=estimated_size,
            buy_fee=buy_fee,
            sell_fee=sell_fee,
            net_profit=net_profit,
            net_spread_pct=net_spread_pct,
            confidence=self._calculate_confidence(spread_pct, net_spread_pct, buy_ex, sell_ex)
        )
        
        self._opportunities_found += 1
        self._recent_ops.add(op_id)
        self._op_history.append(opportunity)
        
        if len(self._op_history) > self._max_history:
            removed = self._op_history.pop(0)
            self._recent_ops.discard(removed.id)
        
        for handler in self._opportunity_handlers:
            try:
                handler(opportunity)
            except Exception as e:
                self.logger.error(f"Opportunity handler error: {e}")
    
    def _calculate_fee(self, exchange: str, price: Decimal, size: Decimal, is_maker: bool = False) -> Decimal:
        """Calculate trading fee for an exchange."""
        with self._lock:
            adapter = self._exchanges.get(exchange)
        
        if not adapter:
            return price * size * Decimal("0.005")
        
        return adapter.calculate_fee(size, price, is_maker)
    
    def _calculate_confidence(self, gross_spread: Decimal, net_spread: Decimal, buy_ex: str, sell_ex: str) -> float:
        """Calculate confidence score for opportunity."""
        confidence = 0.5
        
        if net_spread > Decimal("0.01"):
            confidence += 0.3
        elif net_spread > Decimal("0.005"):
            confidence += 0.2
        elif net_spread > Decimal("0.001"):
            confidence += 0.1
        
        if buy_ex != sell_ex:
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    def get_stats(self) -> Dict:
        """Get detection statistics."""
        stats = {
            "opportunities_found": self._opportunities_found,
            "opportunities_filtered": self._opportunities_filtered,
            "markets_monitored": len(self._books),
            "last_detection": self._last_detection_time.isoformat() if self._last_detection_time else None,
            "recent_opportunities": len(self._op_history)
        }
        
        for handler in self._stats_handlers:
            try:
                handler(stats)
            except Exception as e:
                self.logger.error(f"Stats handler error: {e}")
        
        return stats
    
    def get_recent_opportunities(self, n: int = 10) -> List[ArbOpportunity]:
        """Get n most recent opportunities."""
        return self._op_history[-n:]
    
    def clear_history(self) -> None:
        """Clear opportunity history."""
        self._op_history.clear()
        self._recent_ops.clear()


class ArbDetectorManager:
    """Manage multiple arbitrage detectors for different strategies."""
    
    def __init__(self):
        self._detectors: Dict[str, ArbDetector] = {}
        self.logger = logging.getLogger("arb_detector_manager")
    
    def create_detector(self, name: str, config: Optional[DetectionConfig] = None) -> ArbDetector:
        """Create a new detector."""
        detector = ArbDetector(config)
        self._detectors[name] = detector
        self.logger.info(f"Created detector: {name}")
        return detector
    
    def get_detector(self, name: str) -> Optional[ArbDetector]:
        """Get detector by name."""
        return self._detectors.get(name)
    
    async def start_all(self) -> None:
        """Start all detectors."""
        for name, detector in self._detectors.items():
            self.logger.info(f"Starting detector: {name}")
            await detector.start()
    
    async def stop_all(self) -> None:
        """Stop all detectors."""
        for name, detector in self._detectors.items():
            self.logger.info(f"Stopping detector: {name}")
            await detector.stop()
    
    def get_all_stats(self) -> Dict[str, Dict]:
        """Get stats from all detectors."""
        return {name: det.get_stats() for name, det in self._detectors.items()}


def detect_arbitrage(
    book: AggregatedBook,
    exchange_a: AbstractExchange,
    exchange_b: AbstractExchange,
    min_spread: Decimal = Decimal("0.001")
) -> Optional[ArbOpportunity]:
    """Simple synchronous arbitrage detection."""
    bid_result = book.best_bid_overall()
    ask_result = book.best_ask_overall()
    
    if not bid_result or not ask_result:
        return None
    
    buy_ex, ask_level = ask_result
    sell_ex, bid_level = bid_result
    
    if buy_ex == sell_ex:
        return None
    
    spread = bid_level.price - ask_level.price
    if spread <= 0:
        return None
    
    spread_pct = spread / ask_level.price
    if spread_pct < min_spread:
        return None
    
    buy_adapter = exchange_a if exchange_a.name == buy_ex else exchange_b
    sell_adapter = exchange_a if exchange_a.name == sell_ex else exchange_b
    
    size = min(ask_level.size, bid_level.size)
    buy_fee = buy_adapter.calculate_fee(size, ask_level.price)
    sell_fee = sell_adapter.calculate_fee(size, bid_level.price)
    
    net_profit = spread * size - buy_fee - sell_fee
    
    return ArbOpportunity(
        id=f"simple_{datetime.utcnow().timestamp()}",
        timestamp=datetime.utcnow(),
        market=book.market,
        buy_exchange=buy_ex,
        sell_exchange=sell_ex,
        buy_price=ask_level.price,
        sell_price=bid_level.price,
        gross_spread=spread,
        gross_spread_pct=spread_pct,
        estimated_size=size,
        buy_fee=buy_fee,
        sell_fee=sell_fee,
        net_profit=net_profit,
        net_spread_pct=net_profit / (size * ask_level.price) if size > 0 else Decimal('0')
    )
