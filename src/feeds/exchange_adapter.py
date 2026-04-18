"""Exchange-specific WebSocket adapters."""

import json
from datetime import datetime
from typing import Any, Dict, Optional

from src.feeds.base import MessageFrame, WebSocketClient, WebSocketConfig


class KalshiFeed(WebSocketClient):
    """Kalshi WebSocket feed adapter."""
    
    def __init__(self, api_key: Optional[str] = None, config: Optional[WebSocketConfig] = None):
        # Kalshi WebSocket endpoint
        default_config = config or WebSocketConfig(
            url="wss://api.elections.kalshi.com/v1/ws"
        )
        super().__init__("kalshi", default_config)
        self.api_key = api_key
    
    async def _authenticate(self) -> None:
        """Kalshi uses API key authentication."""
        if self.api_key:
            await self.send({"cmd": "auth", "token": self.api_key})
    
    async def _subscribe(self, channel: str) -> None:
        """Subscribe to market data."""
        # Kalshi uses subscribe command with channel
        await self.send({
            "cmd": "subscribe",
            "channels": [channel]
        })
    
    async def _unsubscribe(self, channel: str) -> None:
        """Unsubscribe from market data."""
        await self.send({
            "cmd": "unsubscribe",
            "channels": [channel]
        })
    
    async def _send_ping(self) -> None:
        """Send heartbeat ping."""
        if self._websocket:
            await self._websocket.ping()

    def _parse_message(self, raw_message: str) -> Optional[MessageFrame]:
        """Parse Kalshi message format."""
        try:
            data = json.loads(raw_message)
            
            # Determine message type
            msg_type = data.get("type", "message")
            
            if msg_type == "orderbook_snapshot" or msg_type == "orderbook_delta":
                return MessageFrame(
                    timestamp=datetime.utcnow(),
                    exchange="kalshi",
                    channel=data.get("channel", "orderbook"),
                    event_type=msg_type,
                    data={
                        "market_id": data.get("market_id"),
                        "bids": data.get("bids", []),
                        "asks": data.get("asks", []),
                        "last_price": data.get("last_price"),
                        "volume": data.get("volume")
                    },
                    raw_message=raw_message
                )
            
            elif msg_type == "trade":
                return MessageFrame(
                    timestamp=datetime.utcnow(),
                    exchange="kalshi",
                    channel="trades",
                    event_type="trade",
                    data={
                        "market_id": data.get("market_id"),
                        "price": data.get("price"),
                        "size": data.get("size"),
                        "side": data.get("side")
                    },
                    raw_message=raw_message
                )
            
            return MessageFrame(
                timestamp=datetime.utcnow(),
                exchange="kalshi",
                channel=data.get("channel", "unknown"),
                event_type=msg_type,
                data=data,
                raw_message=raw_message
            )
            
        except json.JSONDecodeError:
            self.logger.warning(f"Failed to parse message: {raw_message[:100]}...")
            return None
        except Exception as e:
            self.logger.error(f"Parse error: {e}")
            return None


class PolymarketFeed(WebSocketClient):
    """Polymarket WebSocket feed adapter."""
    
    def __init__(self, config: Optional[WebSocketConfig] = None):
        # Polymarket WebSocket endpoint via their Gamma API
        default_config = config or WebSocketConfig(
            url="wss://ws-mumbai.polymarket.com/socket.io/"
        )
        super().__init__("polymarket", default_config)
    
    async def _authenticate(self) -> None:
        """Polymarket WebSocket uses cookie-based auth or JWT."""
        # Authentication typically handled at connection level
        pass
    
    async def _subscribe(self, channel: str) -> None:
        """Subscribe to Polymarket events."""
        # Polymarket uses Socket.IO protocol
        await self.send({
            "type": "subscribe",
            "channel": channel
        })
    
    async def _unsubscribe(self, channel: str) -> None:
        """Unsubscribe from Polymarket events."""
        await self.send({
            "type": "unsubscribe",
            "channel": channel
        })
    
    async def _send_ping(self) -> None:
        """Send heartbeat ping."""
        if self._websocket:
            await self._websocket.ping()

    def _parse_message(self, raw_message: str) -> Optional[MessageFrame]:
        """Parse Polymarket message format."""
        try:
            data = json.loads(raw_message)
            
            # Socket.IO wrapped messages
            if isinstance(data, list):
                # Format: ["event_name", {payload}]
                event_name = data[0] if len(data) > 0 else "unknown"
                payload = data[1] if len(data) > 1 else {}
                
                if event_name in ["book", "price_change"]:
                    return MessageFrame(
                        timestamp=datetime.utcnow(),
                        exchange="polymarket",
                        channel=payload.get("asset_id", "unknown"),
                        event_type=event_name,
                        data={
                            "asset_id": payload.get("asset_id"),
                            "price": payload.get("price"),
                            "side": payload.get("side")
                        },
                        raw_message=raw_message
                    )
                
                elif event_name == "trade":
                    return MessageFrame(
                        timestamp=datetime.utcnow(),
                        exchange="polymarket",
                        channel=payload.get("asset_id", "unknown"),
                        event_type="trade",
                        data={
                            "asset_id": payload.get("asset_id"),
                            "price": payload.get("price"),
                            "size": payload.get("size"),
                            "maker": payload.get("maker")
                        },
                        raw_message=raw_message
                    )
            
            else:
                # Direct message
                return MessageFrame(
                    timestamp=datetime.utcnow(),
                    exchange="polymarket",
                    channel="unknown",
                    event_type="message",
                    data=data,
                    raw_message=raw_message
                )
            
            return None
            
        except json.JSONDecodeError:
            self.logger.warning(f"Failed to parse message: {raw_message[:100]}...")
            return None
        except Exception as e:
            self.logger.error(f"Parse error: {e}")
            return None


class FeedManager:
    """Manage multiple exchange feeds."""
    
    def __init__(self):
        self._feeds: Dict[str, WebSocketClient] = {}
        self._message_handlers: list = []
    
    def add_feed(self, feed: WebSocketClient) -> None:
        """Add a feed to the manager."""
        self._feeds[feed.exchange_name] = feed
        
        # Proxy messages from this feed
        feed.on_message(self._on_feed_message)
    
    def _on_feed_message(self, frame: MessageFrame) -> None:
        """Relay messages to all registered handlers."""
        for handler in self._message_handlers:
            handler(frame)
    
    def on_message(self, handler):
        """Register message handler for all feeds."""
        self._message_handlers.append(handler)
        return handler
    
    def get_feed(self, exchange_name: str) -> Optional[WebSocketClient]:
        """Get feed by exchange name."""
        return self._feeds.get(exchange_name)
    
    async def connect_all(self) -> Dict[str, bool]:
        """Connect to all feeds."""
        results = {}
        for name, feed in self._feeds.items():
            results[name] = await feed.connect()
        return results
    
    async def disconnect_all(self) -> None:
        """Disconnect from all feeds."""
        for feed in self._feeds.values():
            await feed.disconnect()
    
    async def subscribe_all(self, channel: str) -> None:
        """Subscribe to channel on all feeds."""
        for feed in self._feeds.values():
            await feed.subscribe(channel)
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get stats from all feeds."""
        return {name: feed.get_stats() for name, feed in self._feeds.items()}
