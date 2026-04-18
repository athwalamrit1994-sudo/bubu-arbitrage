"""Unit tests for WebSocket feed module."""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, patch, AsyncMock, MagicMock

from src.feeds.base import (
    WebSocketClient,
    WebSocketConfig,
    MessageFrame,
    ConnectionState,
)
from src.feeds.exchange_adapter import KalshiFeed, PolymarketFeed, FeedManager


class MockWebSocketClient(WebSocketClient):
    """Mock WebSocket client for testing."""

    def __init__(self, config=None):
        config = config or WebSocketConfig(url="ws://test")
        super().__init__("test", config)
        self.authenticated = False
        self.subscriptions = []
        self.sent_messages = []

    async def _authenticate(self) -> None:
        self.authenticated = True

    async def _subscribe(self, channel: str) -> None:
        self.subscriptions.append(channel)

    async def _unsubscribe(self, channel: str) -> None:
        if channel in self.subscriptions:
            self.subscriptions.remove(channel)

    def _parse_message(self, raw_message: str) -> MessageFrame:
        return MessageFrame(
            timestamp=datetime.utcnow(),
            exchange="test",
            channel="test_channel",
            event_type="test",
            data={"message": raw_message},
            raw_message=raw_message
        )

    async def _send_ping(self) -> None:
        pass


class TestWebSocketConfig:
    """Tests for WebSocketConfig."""

    def test_default_values(self):
        """Should have reasonable defaults."""
        config = WebSocketConfig(url="ws://test")

        assert config.url == "ws://test"
        assert config.ping_interval == 20.0
        assert config.ping_timeout == 10.0
        assert config.reconnect_delay == 1.0
        assert config.max_reconnect_delay == 60.0
        assert config.max_reconnect_attempts == 10

    def test_custom_values(self):
        """Should accept custom values."""
        config = WebSocketConfig(
            url="ws://custom",
            ping_interval=30.0,
            max_reconnect_attempts=5
        )

        assert config.ping_interval == 30.0
        assert config.max_reconnect_attempts == 5


class TestConnectionState:
    """Tests for ConnectionState enum."""

    def test_states(self):
        """Should have all expected states."""
        states = list(ConnectionState)

        assert ConnectionState.DISCONNECTED in states
        assert ConnectionState.CONNECTING in states
        assert ConnectionState.CONNECTED in states
        assert ConnectionState.RECONNECTING in states
        assert ConnectionState.ERROR in states


class TestMessageFrame:
    """Tests for MessageFrame dataclass."""

    def test_creation(self):
        """Should create message frame."""
        frame = MessageFrame(
            timestamp=datetime.utcnow(),
            exchange="kalshi",
            channel="orderbook",
            event_type="snapshot",
            data={"bids": [], "asks": []},
            raw_message='{"test": true}'
        )

        assert frame.exchange == "kalshi"
        assert frame.channel == "orderbook"
        assert frame.event_type == "snapshot"
        assert "bids" in frame.data


class TestWebSocketClient:
    """Tests for WebSocketClient base class."""

    def test_initial_state(self):
        """Should start in DISCONNECTED state."""
        client = MockWebSocketClient()

        assert client.state == ConnectionState.DISCONNECTED
        assert not client.is_connected()

    def test_event_handlers(self):
        """Should register event handlers."""
        client = MockWebSocketClient()

        @client.on_message
        def handler(frame):
            pass

        assert handler in client._message_handlers

    def test_state_handlers(self):
        """Should register state handlers."""
        client = MockWebSocketClient()
        states = []

        @client.on_state_change
        def handler(state):
            states.append(state)

        # Manually trigger state change
        client._set_state(ConnectionState.CONNECTING)

        assert len(states) == 1
        assert states[0] == ConnectionState.CONNECTING

    def test_get_stats(self):
        """Should return connection stats."""
        client = MockWebSocketClient()

        stats = client.get_stats()

        assert stats["exchange"] == "test"
        assert stats["state"] == "DISCONNECTED"
        assert stats["messages_received"] == 0
        assert stats["messages_sent"] == 0


class TestKalshiFeed:
    """Tests for KalshiFeed adapter."""

    def test_creation(self):
        """Should create KalshiFeed."""
        feed = KalshiFeed(api_key="test_key")

        assert feed.exchange_name == "kalshi"
        assert feed.api_key == "test_key"

    def test_parse_orderbook_snapshot(self):
        """Should parse orderbook snapshot."""
        feed = KalshiFeed()

        message = json.dumps({
            "type": "orderbook_snapshot",
            "channel": "orderbook",
            "market_id": "market-123",
            "bids": [["0.5", "100"]],
            "asks": [["0.6", "100"]]
        })

        frame = feed._parse_message(message)

        assert frame is not None
        assert frame.exchange == "kalshi"
        assert frame.event_type == "orderbook_snapshot"
        assert frame.data["market_id"] == "market-123"

    def test_parse_trade(self):
        """Should parse trade message."""
        feed = KalshiFeed()

        message = json.dumps({
            "type": "trade",
            "market_id": "market-123",
            "price": "0.55",
            "size": "50",
            "side": "buy"
        })

        frame = feed._parse_message(message)

        assert frame is not None
        assert frame.event_type == "trade"
        assert frame.data["price"] == "0.55"

    def test_parse_invalid_json(self):
        """Should handle invalid JSON gracefully."""
        feed = KalshiFeed()

        frame = feed._parse_message("not valid json")

        assert frame is None


class TestPolymarketFeed:
    """Tests for PolymarketFeed adapter."""

    def test_creation(self):
        """Should create PolymarketFeed."""
        feed = PolymarketFeed()

        assert feed.exchange_name == "polymarket"

    def test_parse_socketio_message(self):
        """Should parse Socket.IO wrapped message."""
        feed = PolymarketFeed()

        message = json.dumps([
            "price_change",
            {
                "asset_id": "asset-123",
                "price": "0.65",
                "side": "yes"
            }
        ])

        frame = feed._parse_message(message)

        assert frame is not None
        assert frame.exchange == "polymarket"
        assert frame.event_type == "price_change"
        assert frame.data["asset_id"] == "asset-123"

    def test_parse_trade(self):
        """Should parse trade message."""
        feed = PolymarketFeed()

        message = json.dumps([
            "trade",
            {
                "asset_id": "asset-456",
                "price": "0.70",
                "size": "1000",
                "maker": "0xabc..."
            }
        ])

        frame = feed._parse_message(message)

        assert frame is not None
        assert frame.event_type == "trade"
        assert frame.data["size"] == "1000"


class TestFeedManager:
    """Tests for FeedManager."""

    def test_add_feed(self):
        """Should add feed to manager."""
        manager = FeedManager()
        feed = MockWebSocketClient()

        manager.add_feed(feed)

        assert manager.get_feed("test") == feed

    def test_get_feed_not_found(self):
        """Should return None for unknown feed."""
        manager = FeedManager()

        result = manager.get_feed("unknown")

        assert result is None

    def test_on_message_registration(self):
        """Should register message handler."""
        manager = FeedManager()

        @manager.on_message
        def handler(frame):
            pass

        assert len(manager._message_handlers) == 1

    def test_get_all_stats(self):
        """Should return stats from all feeds."""
        manager = FeedManager()
        feed = MockWebSocketClient()
        manager.add_feed(feed)

        stats = manager.get_all_stats()

        assert "test" in stats
        assert stats["test"]["exchange"] == "test"


@pytest.mark.asyncio
class TestAsyncOperations:
    """Async tests for WebSocket operations."""

    async def test_subscribe_adds_to_channels(self):
        """Should add channel to subscriptions."""
        client = MockWebSocketClient()

        await client.subscribe("orderbook")

        assert "orderbook" in client._subscribed_channels

    async def test_unsubscribe_removes_channel(self):
        """Should remove channel from subscriptions."""
        client = MockWebSocketClient()
        await client.subscribe("orderbook")

        await client.unsubscribe("orderbook")

        assert "orderbook" not in client._subscribed_channels


# Import needed at module level
import json
