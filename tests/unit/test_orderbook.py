"""Unit tests for Order Book module."""

import pytest
from decimal import Decimal
from datetime import datetime

from src.execution.orderbook import (
    PriceLevel,
    OrderBookSnapshot,
    OrderBookSide,
    OrderBook,
    AggregatedBook,
    apply_frame_to_book,
)
from src.feeds.base import MessageFrame


class TestPriceLevel:
    """Tests for PriceLevel dataclass."""

    def test_creation(self):
        """Should create price level."""
        level = PriceLevel(price=Decimal("100.50"), size=Decimal("10"))

        assert level.price == Decimal("100.50")
        assert level.size == Decimal("10")
        assert level.orders == 0


class TestOrderBookSide:
    """Tests for OrderBookSide."""

    def test_bid_side_sorting(self):
        """Bid side should sort descending (highest first)."""
        side = OrderBookSide(is_bid=True)

        side.update(Decimal("100"), Decimal("1"))
        side.update(Decimal("101"), Decimal("2"))
        side.update(Decimal("99"), Decimal("3"))

        levels = side.get_levels(10)
        assert len(levels) == 3
        assert levels[0].price == Decimal("101")  # Highest first
        assert levels[1].price == Decimal("100")
        assert levels[2].price == Decimal("99")

    def test_ask_side_sorting(self):
        """Ask side should sort ascending (lowest first)."""
        side = OrderBookSide(is_bid=False)

        side.update(Decimal("100"), Decimal("1"))
        side.update(Decimal("101"), Decimal("2"))
        side.update(Decimal("99"), Decimal("3"))

        levels = side.get_levels(10)
        assert len(levels) == 3
        assert levels[0].price == Decimal("99")  # Lowest first
        assert levels[1].price == Decimal("100")
        assert levels[2].price == Decimal("101")

    def test_best_price(self):
        """Should return best price level."""
        side = OrderBookSide(is_bid=True)

        side.update(Decimal("100"), Decimal("1"))
        side.update(Decimal("105"), Decimal("2"))

        best = side.best()
        assert best.price == Decimal("105")
        assert best.size == Decimal("2")

    def test_delete_level(self):
        """Should remove level when size is 0."""
        side = OrderBookSide(is_bid=True)

        side.update(Decimal("100"), Decimal("1"))
        side.update(Decimal("100"), Decimal("0"))  # Delete

        assert side.best() is None

    def test_cumulative_volume(self):
        """Should calculate cumulative volume."""
        side = OrderBookSide(is_bid=True)

        side.update(Decimal("100"), Decimal("1"))
        side.update(Decimal("99"), Decimal("2"))
        side.update(Decimal("98"), Decimal("3"))

        cum = side.cumulative_volume(Decimal("99"))
        # Should include prices >= 99 (100 + 99)
        assert cum == Decimal("3")  # 1 + 2

    def test_spread_impact(self):
        """Should calculate execution price for volume."""
        side = OrderBookSide(is_bid=True)

        side.update(Decimal("100"), Decimal("1"))
        side.update(Decimal("99"), Decimal("2"))

        avg_price, remaining = side.get_spread_impact(Decimal("2"), is_buying=False)

        assert avg_price == Decimal("100")  # Filled at 100 (1) + 99 (1)
        assert remaining == Decimal("0")


class TestOrderBook:
    """Tests for OrderBook."""

    def setup_method(self):
        """Create fresh order book."""
        self.book = OrderBook("kalshi", "market-123")

    def test_initial_state(self):
        """Should have empty sides initially."""
        assert len(self.book.bids) == 0
        assert len(self.book.asks) == 0
        assert self.book.best_bid() is None
        assert self.book.best_ask() is None

    def test_apply_snapshot(self):
        """Should apply full snapshot."""
        snapshot = OrderBookSnapshot(
            exchange="kalshi",
            market="market-123",
            timestamp=datetime.utcnow(),
            bids=[
                PriceLevel(Decimal("99"), Decimal("1")),
                PriceLevel(Decimal("98"), Decimal("2")),
            ],
            asks=[
                PriceLevel(Decimal("101"), Decimal("1")),
                PriceLevel(Decimal("102"), Decimal("2")),
            ],
        )

        self.book.apply_snapshot(snapshot)

        assert len(self.book.bids) == 2
        assert len(self.book.asks) == 2
        assert self.book.best_bid().price == Decimal("99")
        assert self.book.best_ask().price == Decimal("101")

    def test_spread_calculation(self):
        """Should calculate bid-ask spread."""
        # Setup book
        self.book.bids.update(Decimal("99"), Decimal("1"))
        self.book.asks.update(Decimal("101"), Decimal("1"))

        spread = self.book.spread()
        assert spread == Decimal("2")  # 101 - 99

    def test_mid_price(self):
        """Should calculate mid price."""
        self.book.bids.update(Decimal("99"), Decimal("1"))
        self.book.asks.update(Decimal("101"), Decimal("1"))

        mid = self.book.mid_price()
        assert mid == Decimal("100")

    def test_is_crossed(self):
        """Should detect crossed book."""
        self.book.bids.update(Decimal("105"), Decimal("1"))  # Bid above ask
        self.book.asks.update(Decimal("101"), Decimal("1"))

        assert self.book.is_crossed()

    def test_to_dict(self):
        """Should serialize to dict."""
        self.book.bids.update(Decimal("99"), Decimal("1"))
        self.book.asks.update(Decimal("101"), Decimal("1"))

        data = self.book.to_dict()

        assert data["exchange"] == "kalshi"
        assert data["market"] == "market-123"
        assert "bids" in data
        assert "asks" in data
        assert "best_bid" in data

    def test_callbacks(self):
        """Should call registered callbacks on update."""
        updates = []

        def callback():
            updates.append(1)

        self.book.on_update(callback)
        self.book.apply_delta(True, Decimal("100"), Decimal("1"))

        assert len(updates) == 1


class TestAggregatedBook:
    """Tests for AggregatedBook."""

    def test_add_remove_books(self):
        """Should manage exchange books."""
        agg = AggregatedBook("market-xyz")

        book1 = OrderBook("kalshi", "market-xyz")
        book2 = OrderBook("polymarket", "market-xyz")

        agg.add_book(book1)
        agg.add_book(book2)

        assert agg.get_book("kalshi") == book1
        assert agg.get_book("polymarket") == book2

        agg.remove_book("kalshi")
        assert agg.get_book("kalshi") is None

    def test_best_bid_overall(self):
        """Should find best bid across exchanges."""
        agg = AggregatedBook("market-xyz")

        kalshi = OrderBook("kalshi", "market-xyz")
        kalshi.bids.update(Decimal("99"), Decimal("1"))

        poly = OrderBook("polymarket", "market-xyz")
        poly.bids.update(Decimal("100"), Decimal("1"))

        agg.add_book(kalshi)
        agg.add_book(poly)

        best = agg.best_bid_overall()
        assert best is not None
        ex, level = best
        assert ex == "polymarket"
        assert level.price == Decimal("100")

    def test_best_ask_overall(self):
        """Should find best ask across exchanges."""
        agg = AggregatedBook("market-xyz")

        kalshi = OrderBook("kalshi", "market-xyz")
        kalshi.asks.update(Decimal("101"), Decimal("1"))

        poly = OrderBook("polymarket", "market-xyz")
        poly.asks.update(Decimal("100"), Decimal("1"))

        agg.add_book(kalshi)
        agg.add_book(poly)

        best = agg.best_ask_overall()
        assert best is not None
        ex, level = best
        assert ex == "polymarket"
        assert level.price == Decimal("100")

    def test_arb_spread(self):
        """Should calculate cross-exchange spread."""
        agg = AggregatedBook("market-xyz")

        kalshi = OrderBook("kalshi", "market-xyz")
        kalshi.bids.update(Decimal("105"), Decimal("1"))  # Bid

        poly = OrderBook("polymarket", "market-xyz")
        poly.asks.update(Decimal("100"), Decimal("1"))  # Ask

        agg.add_book(kalshi)
        agg.add_book(poly)

        spread = agg.arb_spread()
        assert spread == Decimal("5")  # 105 - 100

    def test_is_arb_opportunity(self):
        """Should detect arbitrage opportunity."""
        agg = AggregatedBook("market-xyz")

        kalshi = OrderBook("kalshi", "market-xyz")
        kalshi.bids.update(Decimal("105"), Decimal("1"))

        poly = OrderBook("polymarket", "market-xyz")
        poly.asks.update(Decimal("100"), Decimal("1"))

        agg.add_book(kalshi)
        agg.add_book(poly)

        assert agg.is_arb_opportunity()


class TestApplyFrameToBook:
    """Tests for WebSocket frame integration."""

    def test_apply_snapshot(self):
        """Should apply orderbook_snapshot frame."""
        book = OrderBook("kalshi", "market-123")

        frame = MessageFrame(
            timestamp=datetime.utcnow(),
            exchange="kalshi",
            channel="market-123",
            event_type="orderbook_snapshot",
            data={
                "bids": [["99", "1"], ["98", "2"]],
                "asks": [["101", "1"], ["102", "2"]],
            }
        )

        result = apply_frame_to_book(book, frame)

        assert result is True
        assert book.best_bid().price == Decimal("99")
        assert book.best_ask().price == Decimal("101")

    def test_apply_delta(self):
        """Should apply orderbook_delta frame."""
        book = OrderBook("kalshi", "market-123")

        # Initial snapshot
        book.bids.update(Decimal("100"), Decimal("1"))

        # Delta update
        frame = MessageFrame(
            timestamp=datetime.utcnow(),
            exchange="kalshi",
            channel="market-123",
            event_type="orderbook_delta",
            data={
                "changes": [
                    {"side": "bid", "price": "101", "size": "2"},
                    {"side": "ask", "price": "99", "size": "1"}
                ]
            }
        )

        result = apply_frame_to_book(book, frame)

        assert result is True
        assert book.best_bid().price == Decimal("101")

    def test_apply_trade(self):
        """Should update last price from trade."""
        book = OrderBook("kalshi", "market-123")

        frame = MessageFrame(
            timestamp=datetime.utcnow(),
            exchange="kalshi",
            channel="market-123",
            event_type="trade",
            data={"price": "100.50", "size": "5"}
        )

        result = apply_frame_to_book(book, frame)

        assert result is True
        assert book.last_price == Decimal("100.50")

    def test_skip_unknown_event(self):
        """Should skip unknown event types."""
        book = OrderBook("kalshi", "market-123")

        frame = MessageFrame(
            timestamp=datetime.utcnow(),
            exchange="kalshi",
            channel="market-123",
            event_type="heartbeat",
            data={}
        )

        result = apply_frame_to_book(book, frame)

        assert result is False
