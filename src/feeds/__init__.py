"""WebSocket feed module for Arbitrage System v2.0."""

from src.feeds.base import (
    WebSocketClient,
    WebSocketConfig,
    MessageFrame,
    ConnectionState,
)

from src.feeds.exchange_adapter import (
    KalshiFeed,
    PolymarketFeed,
    FeedManager,
)

__all__ = [
    'WebSocketClient',
    'WebSocketConfig',
    'MessageFrame',
    'ConnectionState',
    'KalshiFeed',
    'PolymarketFeed',
    'FeedManager',
]
