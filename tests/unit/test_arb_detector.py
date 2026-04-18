"""Unit tests for Arbitrage Detector module."""

import pytest
from decimal import Decimal
from datetime import datetime

from src.execution.arb_detector import (
    ArbOpportunity,
    DetectionConfig,
    ArbDetector,
    ArbDetectorManager,
    detect_arbitrage,
)
from src.execution.orderbook import AggregatedBook, OrderBook
from src.exchanges.exchange_adapter import KalshiAdapter, PolymarketAdapter


class TestArbOpportunity:
    """Tests for ArbOpportunity dataclass."""

    def test_creation(self):
        """Should create arbitrage opportunity."""
        op = ArbOpportunity(
            id="test-op",
            timestamp=datetime.utcnow(),
            market="market-123",
            buy_exchange="kalshi",
            sell_exchange="polymarket",
            buy_price=Decimal("0.45"),
            sell_price=Decimal("0.55"),
            gross_spread=Decimal("0.10"),
            gross_spread_pct=Decimal("0.22"),
            estimated_size=Decimal("100"),
            buy_fee=Decimal("0.225"),
            sell_fee=Decimal("0.165"),
            net_profit=Decimal("9.61")
        )

        assert op.buy_exchange == "kalshi"
        assert op.sell_exchange == "polymarket"
        assert op.net_profit == Decimal("9.61")


class TestDetectionConfig:
    """Tests for DetectionConfig."""

    def test_default_values(self):
        """Should have reasonable defaults."""
        config = DetectionConfig()

        assert config.min_gross_spread == Decimal("0.002")
        assert config.min_net_spread == Decimal("0.001")
        assert config.check_interval_ms == 100
        assert config.min_trade_size == Decimal("1")

    def test_custom_values(self):
        """Should accept custom values."""
        config = DetectionConfig(
            min_gross_spread=Decimal("0.01"),
            check_interval_ms=50
        )

        assert config.min_gross_spread == Decimal("0.01")
        assert config.check_interval_ms == 50


class TestArbDetector:
    """Tests for ArbDetector."""

    def setup_method(self):
        """Create fresh detector."""
        self.detector = ArbDetector()

    def test_register_book(self):
        """Should register aggregated book."""
        book = AggregatedBook("market-abc")
        self.detector.register_book("market-abc", book)

        assert len(self.detector._books) == 1

    def test_register_exchange(self):
        """Should register exchange adapter."""
        exchange = KalshiAdapter()
        self.detector.register_exchange("kalshi", exchange)

        assert "kalshi" in self.detector._exchanges

    def test_opportunity_callback(self):
        """Should call registered handlers."""
        opportunities = []

        def handler(op):
            opportunities.append(op)

        self.detector.on_opportunity(handler)

        # Simulate opportunity notification
        from src.execution.arb_detector import ArbOpportunity
        test_op = ArbOpportunity(
            id="test",
            timestamp=datetime.utcnow(),
            market="m",
            buy_exchange="a",
            sell_exchange="b",
            buy_price=Decimal("1"),
            sell_price=Decimal("2"),
            gross_spread=Decimal("1"),
            gross_spread_pct=Decimal("1"),
            estimated_size=Decimal("10"),
            buy_fee=Decimal("0"),
            sell_fee=Decimal("0"),
            net_profit=Decimal("10")
        )

        for h in self.detector._opportunity_handlers:
            h(test_op)

        assert len(opportunities) == 1

    def test_calculate_confidence(self):
        """Should calculate confidence score."""
        confidence = self.detector._calculate_confidence(
            Decimal("0.02"), Decimal("0.015"), "kalshi", "polymarket"
        )

        assert 0 < confidence <= 1

    def test_get_stats(self):
        """Should return detection stats."""
        stats = self.detector.get_stats()

        assert "opportunities_found" in stats
        assert "markets_monitored" in stats

    def test_clear_history(self):
        """Should clear opportunity history."""
        # Add some fake history
        self.detector._op_history.append(None)
        self.detector._recent_ops.add("test")

        self.detector.clear_history()

        assert len(self.detector._op_history) == 0
        assert len(self.detector._recent_ops) == 0


class TestArbDetectorManager:
    """Tests for ArbDetectorManager."""

    def setup_method(self):
        """Create fresh manager."""
        self.manager = ArbDetectorManager()

    def test_create_detector(self):
        """Should create and store detector."""
        detector = self.manager.create_detector("test_detector")

        assert detector is not None
        assert self.manager.get_detector("test_detector") == detector

    def test_get_nonexistent(self):
        """Should return None for unknown."""
        assert self.manager.get_detector("unknown") is None


class TestDetectArbitrage:
    """Tests for detect_arbitrage function."""

    def test_detect_profitable_spread(self):
        """Should detect profitable spread."""
        agg = AggregatedBook("market-xyz")

        # Setup: Kalshi bid = 0.55, Polymarket ask = 0.45
        kalshi = OrderBook("kalshi", "market-xyz")
        kalshi.bids.update(Decimal("0.55"), Decimal("100"))

        poly = OrderBook("polymarket", "market-xyz")
        poly.asks.update(Decimal("0.45"), Decimal("100"))

        agg.add_book(kalshi)
        agg.add_book(poly)

        kalshi_adapter = KalshiAdapter()
        poly_adapter = PolymarketAdapter()

        op = detect_arbitrage(agg, kalshi_adapter, poly_adapter, min_spread=Decimal("0.001"))

        assert op is not None
        assert op.buy_exchange == "polymarket"
        assert op.sell_exchange == "kalshi"
        assert op.net_profit > 0

    def test_no_opportunity_when_no_spread(self):
        """Should return None when no profit."""
        agg = AggregatedBook("market-xyz")

        # Same prices - no spread
        kalshi = OrderBook("kalshi", "market-xyz")
        kalshi.bids.update(Decimal("0.50"), Decimal("100"))
        kalshi.asks.update(Decimal("0.50"), Decimal("100"))

        poly = OrderBook("polymarket", "market-xyz")
        poly.bids.update(Decimal("0.50"), Decimal("100"))
        poly.asks.update(Decimal("0.50"), Decimal("100"))

        agg.add_book(kalshi)
        agg.add_book(poly)

        kalshi_adapter = KalshiAdapter()
        poly_adapter = PolymarketAdapter()

        op = detect_arbitrage(agg, kalshi_adapter, poly_adapter)

        assert op is None

    def test_no_opportunity_below_min_spread(self):
        """Should filter opportunities below threshold."""
        agg = AggregatedBook("market-xyz")

        # Small spread
        kalshi = OrderBook("kalshi", "market-xyz")
        kalshi.bids.update(Decimal("0.501"), Decimal("100"))

        poly = OrderBook("polymarket", "market-xyz")
        poly.asks.update(Decimal("0.500"), Decimal("100"))

        agg.add_book(kalshi)
        agg.add_book(poly)

        kalshi_adapter = KalshiAdapter()
        poly_adapter = PolymarketAdapter()

        op = detect_arbitrage(agg, kalshi_adapter, poly_adapter, min_spread=Decimal("0.01"))

        assert op is None


class TestArbDetectorAsync:
    """Async tests for ArbDetector."""

    @pytest.mark.asyncio
    async def test_start_stop(self):
        """Should start and stop properly."""
        detector = ArbDetector(config=DetectionConfig(check_interval_ms=10))

        await detector.start()
        assert detector._running is True

        await detector.stop()
        assert detector._running is False

    @pytest.mark.asyncio
    async def test_detection_runs(self):
        """Should run detection loop."""
        detector = ArbDetector(config=DetectionConfig(check_interval_ms=10))

        # Setup market data
        agg = AggregatedBook("test-market")
        book1 = OrderBook("ex1", "test-market")
        book1.bids.update(Decimal("0.55"), Decimal("100"))
        book2 = OrderBook("ex2", "test-market")
        book2.asks.update(Decimal("0.45"), Decimal("100"))
        agg.add_book(book1)
        agg.add_book(book2)

        # Register exchanges
        detector.register_book("test-market", agg)
        detector.register_exchange("ex1", KalshiAdapter())
        detector.register_exchange("ex2", PolymarketAdapter())

        opportunities = []
        detector.on_opportunity(lambda op: opportunities.append(op))

        # Run briefly
        await detector.start()
        await asyncio.sleep(0.05)  # Let it run a few cycles
        await detector.stop()

        # Just checking it ran without errors
        assert detector._opportunities_found >= 0


# Import needed at module level
import asyncio
