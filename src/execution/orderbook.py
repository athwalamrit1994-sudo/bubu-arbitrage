"""Order Book implementation for Arbitrage System v2.0."""

import heapq
import logging
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Tuple, Callable
from collections import defaultdict
import threading


@dataclass
class PriceLevel:
    """Single price level in order book."""
    price: Decimal
    size: Decimal
    orders: int = field(default=0)  # Number of orders at this level (L3 books)


@dataclass
class OrderBookSnapshot:
    """Snapshot of order book state."""
    exchange: str
    market: str
    timestamp: datetime
    bids: List[PriceLevel]
    asks: List[PriceLevel]
    last_price: Optional[Decimal] = None
    last_size: Optional[Decimal] = None


class OrderBookSide:
    """Represents one side of the order book (bids or asks)."""
    
    def __init__(self, is_bid: bool, max_depth: int = 100):
        self.is_bid = is_bid  # True for bids, False for asks
        self.max_depth = max_depth
        self._levels: Dict[Decimal, PriceLevel] = {}
        self._sorted_prices: List[Decimal] = []
        self._lock = threading.RLock()
    
    def update(self, price: Decimal, size: Decimal, is_snapshot: bool = False):
        """Update or delete a price level."""
        with self._lock:
            if size == 0:
                # Delete level
                self._levels.pop(price, None)
            else:
                # Update/insert level
                if price not in self._levels:
                    self._levels[price] = PriceLevel(price, size)
                else:
                    self._levels[price].size = size
            
            # Rebuild sorted prices
            self._sorted_prices = sorted(
                self._levels.keys(),
                reverse=self.is_bid  # Descending for bids, ascending for asks
            )
    
    def get_levels(self, depth: int = 10) -> List[PriceLevel]:
        """Get price levels up to specified depth."""
        with self._lock:
            prices = self._sorted_prices[:depth]
            return [self._levels[p] for p in prices if p in self._levels]
    
    def best(self) -> Optional[PriceLevel]:
        """Get best price level."""
        with self._lock:
            if self._sorted_prices:
                best_price = self._sorted_prices[0]
                return self._levels.get(best_price)
            return None
    
    def volume_at_price(self, price: Decimal) -> Decimal:
        """Get volume at specific price level."""
        with self._lock:
            level = self._levels.get(price)
            return level.size if level else Decimal('0')
    
    def cumulative_volume(self, price: Decimal) -> Decimal:
        """Get cumulative volume up to price level (for bids: >= price, for asks: <= price)."""
        with self._lock:
            total = Decimal('0')
            for p in self._sorted_prices:
                level = self._levels.get(p)
                if level:
                    if self.is_bid:
                        if p < price:
                            break
                    else:
                        if p > price:
                            break
                    total += level.size
            return total
    
    def get_spread_impact(self, volume: Decimal, is_buying: bool) -> Tuple[Decimal, Decimal]:
        """
        Calculate average execution price for a given volume.
        Returns (avg_price, remaining_volume).
        """
        with self._lock:
            if volume <= 0:
                return Decimal('0'), volume
            
            total_cost = Decimal('0')
            remaining = volume
            
            for price in self._sorted_prices:
                level = self._levels.get(price)
                if not level:
                    continue
                
                take = min(level.size, remaining)
                total_cost += take * price
                remaining -= take
                
                if remaining == 0:
                    break
            
            executed = volume - remaining
            if executed == 0:
                return Decimal('0'), volume
            
            return total_cost / executed, remaining
    
    def is_crossed(self, other_side: 'OrderBookSide') -> bool:
        """Check if this side is crossed with the other side (bid >= ask)."""
        with self._lock:
            our_best = self.best()
            their_best = other_side.best()
            
            if not our_best or not their_best:
                return False
            
            return our_best.price >= their_best.price
    
    def __len__(self) -> int:
        """Number of price levels."""
        with self._lock:
            return len(self._levels)


class OrderBook:
    """Full L2 order book for a single market/exchange."""
    
    def __init__(self, exchange: str, market: str, max_depth: int = 100):
        self.exchange = exchange
        self.market = market
        self.max_depth = max_depth
        self.bids = OrderBookSide(is_bid=True, max_depth=max_depth)
        self.asks = OrderBookSide(is_bid=False, max_depth=max_depth)
        self.last_update: Optional[datetime] = None
        self.last_price: Optional[Decimal] = None
        self.last_size: Optional[Decimal] = None
        self.sequence: int = 0
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # Callbacks
        self._update_callbacks: List[Callable[[], None]] = []
    
    def apply_snapshot(self, snapshot: OrderBookSnapshot):
        """Apply full order book snapshot."""
        # Clear existing
        self.bids._levels.clear()
        self.asks._levels.clear()
        
        # Apply new levels
        for level in snapshot.bids:
            self.bids.update(level.price, level.size, is_snapshot=True)
        
        for level in snapshot.asks:
            self.asks.update(level.price, level.size, is_snapshot=True)
        
        self.last_update = snapshot.timestamp
        self.last_price = snapshot.last_price
        self.sequence = 0
        
        self._notify_update()
    
    def apply_delta(self, is_bid: bool, price: Decimal, size: Decimal, sequence: int = 0):
        """Apply book delta (individual level update)."""
        side = self.bids if is_bid else self.asks
        side.update(price, size)
        
        self.last_update = datetime.utcnow()
        if sequence > 0:
            self.sequence = sequence
        
        self._notify_update()
    
    def best_bid(self) -> Optional[PriceLevel]:
        """Get best bid price level."""
        return self.bids.best()
    
    def best_ask(self) -> Optional[PriceLevel]:
        """Get best ask price level."""
        return self.asks.best()
    
    def spread(self) -> Optional[Decimal]:
        """Calculate bid-ask spread."""
        bid = self.best_bid()
        ask = self.best_ask()
        
        if bid and ask:
            return ask.price - bid.price
        return None
    
    def spread_percent(self) -> Optional[Decimal]:
        """Calculate spread as percentage of mid price."""
        spread = self.spread()
        mid = self.mid_price()
        
        if spread and mid and mid > 0:
            return (spread / mid) * 100
        return None
    
    def mid_price(self) -> Optional[Decimal]:
        """Calculate mid price."""
        bid = self.best_bid()
        ask = self.best_ask()
        
        if bid and ask:
            return (bid.price + ask.price) / 2
        return None
    
    def weighted_mid_price(self, volume: Decimal) -> Optional[Decimal]:
        """Calculate volume-weighted mid price."""
        if volume <= 0:
            return self.mid_price()
        
        bid_impact, _ = self.bids.get_spread_impact(volume / 2, is_buying=False)
        ask_impact, _ = self.asks.get_spread_impact(volume / 2, is_buying=True)
        
        if bid_impact > 0 and ask_impact > 0:
            return (bid_impact + ask_impact) / 2
        return self.mid_price()
    
    def is_crossed(self) -> bool:
        """Check if bid >= ask (crossed book)."""
        return self.bids.is_crossed(self.asks)
    
    def get_snapshot(self, depth: int = 10) -> OrderBookSnapshot:
        """Get current snapshot."""
        return OrderBookSnapshot(
            exchange=self.exchange,
            market=self.market,
            timestamp=self.last_update or datetime.utcnow(),
            bids=self.bids.get_levels(depth),
            asks=self.asks.get_levels(depth),
            last_price=self.last_price,
            last_size=self.last_size
        )
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "exchange": self.exchange,
            "market": self.market,
            "timestamp": self.last_update.isoformat() if self.last_update else None,
            "bids": [(str(l.price), str(l.size)) for l in self.bids.get_levels(10)],
            "asks": [(str(l.price), str(l.size)) for l in self.asks.get_levels(10)],
            "best_bid": str(self.best_bid().price) if self.best_bid() else None,
            "best_ask": str(self.best_ask().price) if self.best_ask() else None,
            "spread": str(self.spread()) if self.spread() else None,
            "mid_price": str(self.mid_price()) if self.mid_price() else None
        }
    
    def on_update(self, callback: Callable[[], None]):
        """Register callback for book updates."""
        self._update_callbacks.append(callback)
    
    def _notify_update(self):
        """Notify all callbacks of update."""
        for callback in self._update_callbacks:
            try:
                callback()
            except Exception as e:
                self.logger.error(f"Update callback error: {e}")


class AggregatedBook:
    """Aggregated order book from multiple exchanges."""
    
    def __init__(self, market: str):
        self.market = market
        self._books: Dict[str, OrderBook] = {}
        self._lock = threading.RLock()
    
    def add_book(self, book: OrderBook):
        """Add an exchange's order book."""
        with self._lock:
            self._books[book.exchange] = book
    
    def remove_book(self, exchange: str):
        """Remove an exchange's order book."""
        with self._lock:
            self._books.pop(exchange, None)
    
    def get_book(self, exchange: str) -> Optional[OrderBook]:
        """Get specific exchange's book."""
        with self._lock:
            return self._books.get(exchange)
    
    def best_bid_overall(self) -> Optional[Tuple[str, PriceLevel]]:
        """Get highest bid across all exchanges. Returns (exchange, level)."""
        with self._lock:
            best = None
            best_exchange = None
            
            for exchange, book in self._books.items():
                bid = book.best_bid()
                if bid and (best is None or bid.price > best.price):
                    best = bid
                    best_exchange = exchange
            
            return (best_exchange, best) if best else None
    
    def best_ask_overall(self) -> Optional[Tuple[str, PriceLevel]]:
        """Get lowest ask across all exchanges. Returns (exchange, level)."""
        with self._lock:
            best = None
            best_exchange = None
            
            for exchange, book in self._books.items():
                ask = book.best_ask()
                if ask and (best is None or ask.price < best.price):
                    best = ask
                    best_exchange = exchange
            
            return (best_exchange, best) if best else None
    
    def arb_spread(self) -> Optional[Decimal]:
        """Calculate arbitrage spread (best bid - best ask across exchanges)."""
        with self._lock:
            bid_result = self.best_bid_overall()
            ask_result = self.best_ask_overall()
            
            if not bid_result or not ask_result:
                return None
            
            _, bid = bid_result
            _, ask = ask_result
            
            return bid.price - ask.price
    
    def is_arb_opportunity(self) -> bool:
        """Check if arbitrage opportunity exists."""
        spread = self.arb_spread()
        return spread is not None and spread > 0
    
    def get_all_books(self) -> Dict[str, OrderBook]:
        """Get all registered books."""
        with self._lock:
            return dict(self._books)
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        with self._lock:
            return {
                "market": self.market,
                "num_exchanges": len(self._books),
                "books": {ex: book.to_dict() for ex, book in self._books.items()}
            }


# Integration helper
from src.feeds.base import MessageFrame


def apply_frame_to_book(book: OrderBook, frame: MessageFrame) -> bool:
    """
    Apply a WebSocket message frame to an order book.
    Returns True if book was updated.
    """
    try:
        event_type = frame.event_type.lower()
        data = frame.data
        
        if event_type in ('orderbook_snapshot', 'snapshot'):
            # Full snapshot - rebuild book
            bids = [
                PriceLevel(Decimal(str(p[0])), Decimal(str(p[1])))
                for p in data.get('bids', [])
            ]
            asks = [
                PriceLevel(Decimal(str(p[0])), Decimal(str(p[1])))
                for p in data.get('asks', [])
            ]
            
            snapshot = OrderBookSnapshot(
                exchange=frame.exchange,
                market=frame.channel,
                timestamp=frame.timestamp,
                bids=bids,
                asks=asks,
                last_price=Decimal(str(lp)) if (lp := data.get('last_price')) else None
            )
            book.apply_snapshot(snapshot)
            return True
        
        elif event_type in ('orderbook_delta', 'delta', 'l2update'):
            # Delta update
            changes = data.get('changes', [])
            for change in changes:
                side = change.get('side', 'bid')
                is_bid = side.lower() in ('bid', 'buy')
                price = Decimal(str(change.get('price', 0)))
                size = Decimal(str(change.get('size', 0)))
                book.apply_delta(is_bid, price, size)
            return True
        
        elif event_type == 'trade':
            # Update last price
            price = data.get('price')
            size = data.get('size')
            if price is not None:
                book.last_price = Decimal(str(price))
            if size is not None:
                book.last_size = Decimal(str(size))
            return True
        
        return False
        
    except Exception as e:
        logging.getLogger(__name__).error(f"Failed to apply frame: {e}")
        return False
