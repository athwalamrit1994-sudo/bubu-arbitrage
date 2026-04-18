"""Data Ingestion Layer - WebSocket clients for Polymarket and Kalshi."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Callable, Dict, List, Optional, Set

import websockets
from pydantic import BaseModel, ValidationError, field_validator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Venue(Enum):
    """Trading venues."""
    POLYMARKET = "polymarket"
    KALSHI = "kalshi"


class MarketSide(Enum):
    """Market sides."""
    YES = "yes"
    NO = "no"


class OrderBookLevel(BaseModel):
    """Single order book level."""
    price: float
    quantity: float
    total: float
    
    @field_validator("price", "quantity", "total")
    @classmethod
    def check_positive(cls, v: float) -> float:
        if v < 0:
            raise ValueError(f"Value must be positive, got {v}")
        return v


class OrderBookSnapshot(BaseModel):
    """Order book snapshot for a single market."""
    venue: Venue
    market_id: str
    event_name: str
    timestamp: datetime
    yes_levels: List[OrderBookLevel] = []
    no_levels: List[OrderBookLevel] = []
    
    @field_validator("market_id", "event_name")
    @classmethod
    def check_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Field cannot be empty")
        return v.strip()


class WebSocketClient:
    """WebSocket client with reconnection logic."""
    
    def __init__(
        self,
        name: str,
        ws_url: str,
        on_message: Callable[[str], None],
        on_disconnect: Optional[Callable[[], None]] = None,
        reconnection_delay: float = 5.0,
        max_reconnection_attempts: int = 10,
    ):
        self.name = name
        self.ws_url = ws_url
        self.on_message = on_message
        self.on_disconnect = on_disconnect or (lambda: logger.info(f"{self.name} disconnected"))
        self.reconnection_delay = reconnection_delay
        self.max_reconnection_attempts = max_reconnection_attempts
        
        self._ws: Optional[websockets.WebSocketClientProtocol] = None
        self._connected = False
        self._running = False
        self._thread: Optional[asyncio.Task] = None
        self._reconnection_attempts = 0
    
    async def connect(self) -> bool:
        """Connect to WebSocket server."""
        try:
            self._ws = await websockets.connect(self.ws_url)
            self._connected = True
            self._reconnection_attempts = 0
            logger.info(f"{self.name} connected to {self.ws_url}")
            return True
        except Exception as e:
            logger.error(f"{self.name} connection failed: {e}")
            self._connected = False
            return False
    
    async def disconnect(self) -> None:
        """Disconnect from WebSocket server."""
        if self._ws:
            await self._ws.close()
            self._ws = None
            self._connected = False
            logger.info(f"{self.name} disconnected")
    
    async def _reconnect(self) -> bool:
        """Attempt reconnection with exponential backoff."""
        if self._reconnection_attempts >= self.max_reconnection_attempts:
            logger.error(f"{self.name} max reconnection attempts reached")
            self._connected = False
            return False
        
        self._reconnection_attempts += 1
        delay = self.reconnection_delay * (2 ** (self._reconnection_attempts - 1))
        logger.info(f"{self.name} reconnecting in {delay}s (attempt {self._reconnection_attempts})")
        await asyncio.sleep(delay)
        return await self.connect()
    
    async def _run(self) -> None:
        """Main connection loop."""
        while self._running:
            if not self._connected:
                if not await self._reconnect():
                    break
                continue
            
            try:
                async for message in self._ws:
                    self.on_message(message)
            except websockets.exceptions.ConnectionClosed:
                logger.warning(f"{self.name} connection closed, attempting reconnect")
                self._connected = False
                self.on_disconnect()
            except Exception as e:
                logger.error(f"{self.name} error: {e}")
                self._connected = False
                self.on_disconnect()
    
    async def start(self) -> None:
        """Start the WebSocket client."""
        self._running = True
        self._thread = asyncio.create_task(self._run())
        logger.info(f"{self.name} started")
    
    async def stop(self) -> None:
        """Stop the WebSocket client."""
        self._running = False
        if self._thread:
            self._thread.cancel()
        await self.disconnect()
        logger.info(f"{self.name} stopped")
    
    async def send(self, message: str) -> None:
        """Send message to WebSocket server."""
        if not self._connected or not self._ws:
            raise RuntimeError(f"{self.name} not connected")
        await self._ws.send(message)


class PolymarketClient(WebSocketClient):
    """Polymarket CLOB WebSocket client."""
    
    def __init__(
        self,
        on_order_book_update: Callable[[OrderBookSnapshot], None],
        reconnection_delay: float = 5.0,
        max_reconnection_attempts: int = 10,
    ):
        super().__init__(
            name="Polymarket",
            ws_url="wss://clob.poly.market/api/ws",
            on_message=self._handle_message,
            reconnection_delay=reconnection_delay,
            max_reconnection_attempts=max_reconnection_attempts,
        )
        self.on_order_book_update = on_order_book_update
        self._order_books: Dict[str, OrderBookSnapshot] = {}
    
    def _handle_message(self, message: str) -> None:
        """Handle incoming Polymarket messages."""
        try:
            data = json.loads(message)
            
            # Handle order book snapshot/update
            if data.get("type") in ("orderbook_snapshot", "orderbook_update"):
                self._process_order_book(data)
            
            # Handle order execution
            elif data.get("type") == "order_execution":
                self._process_order_execution(data)
            
            else:
                logger.debug(f"Polymarket unknown message type: {data}")
        
        except json.JSONDecodeError as e:
            logger.error(f"Polymarket JSON decode error: {e}")
        except Exception as e:
            logger.error(f"Polymarket message handling error: {e}")
    
    def _process_order_book(self, data: Dict) -> None:
        """Process order book data."""
        try:
            market_id = data.get("marketId")
            if not market_id:
                logger.warning("Polymarket: Missing marketId in order book data")
                return
            
            # Extract YES and NO levels
            yes_levels = []
            no_levels = []
            
            for side in ["bids", "asks"]:
                if side not in data:
                    continue
                
                for level_data in data[side]:
                    level = OrderBookLevel(
                        price=level_data.get("price", 0),
                        quantity=level_data.get("quantity", 0),
                        total=level_data.get("total", 0),
                    )
                    
                    if level_data.get("side") == "bid":
                        yes_levels.append(level)
                    else:
                        no_levels.append(level)
            
            snapshot = OrderBookSnapshot(
                venue=Venue.POLYMARKET,
                market_id=market_id,
                event_name=data.get("eventName", ""),
                timestamp=datetime.now(),
                yes_levels=yes_levels,
                no_levels=no_levels,
            )
            
            self._order_books[market_id] = snapshot
            self.on_order_book_update(snapshot)
        
        except ValidationError as e:
            logger.error(f"Polymarket order book validation error: {e}")
        except Exception as e:
            logger.error(f"Polymarket order book processing error: {e}")
    
    def _process_order_execution(self, data: Dict) -> None:
        """Process order execution data."""
        logger.debug(f"Polymarket execution: {data}")
    
    async def subscribe_order_book(self, market_ids: List[str]) -> None:
        """Subscribe to order book updates for specific markets."""
        if not self._connected:
            raise RuntimeError("Polymarket: Not connected")
        
        message = json.dumps({
            "type": "subscribe",
            "markets": market_ids,
        })
        await self.send(message)
        logger.info(f"Polymarket: Subscribed to markets: {market_ids}")
    
    def get_order_book(self, market_id: str) -> Optional[OrderBookSnapshot]:
        """Get cached order book for a market."""
        return self._order_books.get(market_id)
    
    def get_side_price(self, market_id: str, side: MarketSide) -> Optional[float]:
        """Get best price for a market side."""
        book = self.get_order_book(market_id)
        if not book:
            return None
        
        levels = book.yes_levels if side == MarketSide.YES else book.no_levels
        if not levels:
            return None
        
        # Bids are best when price is highest, asks when lowest
        prices = [level.price for level in levels]
        if side == MarketSide.YES:
            return max(prices)  # YES = bid (buy)
        else:
            return min(prices)  # NO = ask (sell)


class KalshiClient(WebSocketClient):
    """Kalshi WebSocket client."""
    
    def __init__(
        self,
        on_order_book_update: Callable[[OrderBookSnapshot], None],
        reconnection_delay: float = 5.0,
        max_reconnection_attempts: int = 10,
    ):
        super().__init__(
            name="Kalshi",
            ws_url="wss://trading.kalshi.com/ws",
            on_message=self._handle_message,
            reconnection_delay=reconnection_delay,
            max_reconnection_attempts=max_reconnection_attempts,
        )
        self.on_order_book_update = on_order_book_update
        self._order_books: Dict[str, OrderBookSnapshot] = {}
    
    def _handle_message(self, message: str) -> None:
        """Handle incoming Kalshi messages."""
        try:
            data = json.loads(message)
            
            # Handle order book messages
            if data.get("type") == "order_book":
                self._process_order_book(data)
            
            # Handle trade messages
            elif data.get("type") == "trade":
                self._process_trade(data)
            
            # Handle subscription confirmation
            elif data.get("type") == "subscribed":
                logger.info(f"Kalshi subscribed to: {data.get('channels', [])}")
            
            else:
                logger.debug(f"Kalshi unknown message type: {data}")
        
        except json.JSONDecodeError as e:
            logger.error(f"Kalshi JSON decode error: {e}")
        except Exception as e:
            logger.error(f"Kalshi message handling error: {e}")
    
    def _process_order_book(self, data: Dict) -> None:
        """Process order book data."""
        try:
            market_id = data.get("event_symbol")
            if not market_id:
                logger.warning("Kalshi: Missing event_symbol in order book data")
                return
            
            yes_levels = []
            no_levels = []
            
            # Process bids (YES side)
            for level_data in data.get("bids", []):
                level = OrderBookLevel(
                    price=level_data.get("price", 0),
                    quantity=level_data.get("quantity", 0),
                    total=level_data.get("total", 0),
                )
                yes_levels.append(level)
            
            # Process asks (NO side)
            for level_data in data.get("asks", []):
                level = OrderBookLevel(
                    price=level_data.get("price", 0),
                    quantity=level_data.get("quantity", 0),
                    total=level_data.get("total", 0),
                )
                no_levels.append(level)
            
            snapshot = OrderBookSnapshot(
                venue=Venue.KALSHI,
                market_id=market_id,
                event_name=data.get("event_title", ""),
                timestamp=datetime.now(),
                yes_levels=yes_levels,
                no_levels=no_levels,
            )
            
            self._order_books[market_id] = snapshot
            self.on_order_book_update(snapshot)
        
        except ValidationError as e:
            logger.error(f"Kalshi order book validation error: {e}")
        except Exception as e:
            logger.error(f"Kalshi order book processing error: {e}")
    
    def _process_trade(self, data: Dict) -> None:
        """Process trade data."""
        logger.debug(f"Kalshi trade: {data}")
    
    async def subscribe_order_book(self, market_ids: List[str]) -> None:
        """Subscribe to order book updates for specific markets."""
        if not self._connected:
            raise RuntimeError("Kalshi: Not connected")
        
        message = json.dumps({
            "type": "subscribe",
            "channels": [
                {"channel": "order_book", "market_id": mid} for mid in market_ids
            ],
        })
        await self.send(message)
        logger.info(f"Kalshi: Subscribed to markets: {market_ids}")
    
    def get_order_book(self, market_id: str) -> Optional[OrderBookSnapshot]:
        """Get cached order book for a market."""
        return self._order_books.get(market_id)
    
    def get_side_price(self, market_id: str, side: MarketSide) -> Optional[float]:
        """Get best price for a market side."""
        book = self.get_order_book(market_id)
        if not book:
            return None
        
        levels = book.yes_levels if side == MarketSide.YES else book.no_levels
        if not levels:
            return None
        
        # Kalshi: YES = buy, NO = sell
        prices = [level.price for level in levels]
        if side == MarketSide.YES:
            return max(prices)  # YES = bid (buy)
        else:
            return min(prices)  # NO = ask (sell)


class MarketMatcher:
    """Matches identical events across Polymarket and Kalshi."""
    
    def __init__(self):
        self._poly_events: Dict[str, OrderBookSnapshot] = {}
        self._kalshi_events: Dict[str, OrderBookSnapshot] = {}
        self._matches: Dict[str, Set[str]] = {}  # poly_id -> set of kalshi_ids
    
    def add_polymarket_event(self, snapshot: OrderBookSnapshot) -> None:
        """Add/Update Polymarket event."""
        if snapshot.venue != Venue.POLYMARKET:
            raise ValueError("Expected Polymarket venue")
        self._poly_events[snapshot.market_id] = snapshot
        logger.info(f"Polymarket event added: {snapshot.market_id}")
    
    def add_kalshi_event(self, snapshot: OrderBookSnapshot) -> None:
        """Add/Update Kalshi event."""
        if snapshot.venue != Venue.KALSHI:
            raise ValueError("Expected Kalshi venue")
        
        # Try to match with existing Polymarket events
        matched_poly = self._find_matching_polygon_events(snapshot)
        
        if matched_poly:
            kalshi_id = snapshot.market_id
            for poly_id in matched_poly:
                if poly_id not in self._matches:
                    self._matches[poly_id] = set()
                self._matches[poly_id].add(kalshi_id)
            
            logger.info(f"Kalshi event matched: {kalshi_id} <- {matched_poly}")
        
        self._kalshi_events[snapshot.market_id] = snapshot
    
    def _find_matching_polygon_events(self, kalshi_snapshot: OrderBookSnapshot) -> Set[str]:
        """Find matching Polymarket events for a Kalshi event."""
        matched = set()
        
        for poly_id, poly_snapshot in self._poly_events.items():
            if self._events_match(poly_snapshot, kalshi_snapshot):
                matched.add(poly_id)
        
        return matched
    
    def _events_match(self, poly: OrderBookSnapshot, kalshi: OrderBookSnapshot) -> bool:
        """Check if two events match (same underlying outcome)."""
        # Normalize event names for comparison
        poly_name = self._normalize_event_name(poly.event_name)
        kalshi_name = self._normalize_event_name(kalshi.event_name)
        
        # Check for common patterns
        # Example: "Will the Federal Reserve raise interest rates in 2024?"
        # Polymarket: "Fed Rate Hike 2024"
        # Kalshi: "FED-2024-YES"
        
        # Strategy 1: Check if event names are similar
        if self._names_similar(poly_name, kalshi_name):
            return True
        
        # Strategy 2: Check if event contains same key terms
        poly_terms = set(poly_name.lower().split())
        kalshi_terms = set(kalshi_name.lower().split())
        
        # Check for significant overlap
        common_terms = poly_terms.intersection(kalshi_terms)
        if len(common_terms) >= 2:  # At least 2 matching terms
            return True
        
        return False
    
    def _normalize_event_name(self, name: str) -> str:
        """Normalize event name for comparison."""
        # Remove special characters, convert to lowercase
        import re
        name = re.sub(r'[^\w\s]', ' ', name)
        name = name.lower().strip()
        return name
    
    def _names_similar(self, name1: str, name2: str) -> bool:
        """Check if two names are similar (Jaccard similarity)."""
        words1 = set(name1.split())
        words2 = set(name2.split())
        
        if not words1 or not words2:
            return False
        
        intersection = len(words1 & words2)
        union = len(words1 | words2)
        
        return intersection / union >= 0.5  # 50% similarity threshold
    
    def get_matches(self, poly_id: str) -> Set[str]:
        """Get matching Kalshi events for a Polymarket event."""
        return self._matches.get(poly_id, set())
    
    def get_all_matches(self) -> Dict[str, Set[str]]:
        """Get all matched event pairs."""
        return self._matches.copy()
    
    def get_kalshi_for_poly(self, poly_id: str) -> Optional[str]:
        """Get first matching Kalshi event for a Polymarket event."""
        matches = self._matches.get(poly_id)
        if matches:
            return list(matches)[0]
        return None


# Factory function to create clients
def create_clients(
    on_poly_order_book: Callable[[OrderBookSnapshot], None],
    on_kalshi_order_book: Callable[[OrderBookSnapshot], None],
) -> tuple[PolymarketClient, KalshiClient, MarketMatcher]:
    """Create all WebSocket clients with shared data structures."""
    matcher = MarketMatcher()
    
    polymarket = PolymarketClient(
        on_order_book_update=lambda s: (
            on_poly_order_book(s),
            matcher.add_polymarket_event(s),
        ),
    )
    
    kalshi = KalshiClient(
        on_order_book_update=lambda s: (
            on_kalshi_order_book(s),
            matcher.add_kalshi_event(s),
        ),
    )
    
    return polymarket, kalshi, matcher
