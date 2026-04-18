"""Abstract base class for exchange adapters."""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Optional, Tuple, Callable
from datetime import datetime
from enum import Enum


class OrderSide(Enum):
    """Order side enumeration."""
    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    """Order type enumeration."""
    LIMIT = "limit"
    MARKET = "market"


class OrderStatus(Enum):
    """Order status enumeration."""
    PENDING = "pending"
    OPEN = "open"
    FILLED = "filled"
    PARTIALLY_FILLED = "partially_filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


@dataclass
class Order:
    """Order details."""
    id: str
    market: str
    side: OrderSide
    order_type: OrderType
    size: Decimal
    price: Optional[Decimal] = None
    status: OrderStatus = OrderStatus.PENDING
    filled_size: Decimal = Decimal('0')
    remaining_size: Decimal = Decimal('0')
    fee: Decimal = Decimal('0')
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class MarketInfo:
    """Market/contract information."""
    id: str
    symbol: str
    status: str
    min_size: Decimal
    max_size: Decimal
    tick_size: Decimal
    fees: Dict[str, Decimal]  # e.g., {"maker": 0.002, "taker": 0.003}


@dataclass
class Balance:
    """Account balance."""
    currency: str
    available: Decimal
    hold: Decimal
    total: Decimal


@dataclass
class TradeExecution:
    """Trade execution details."""
    id: str
    order_id: str
    market: str
    side: OrderSide
    size: Decimal
    price: Decimal
    fee: Decimal
    timestamp: datetime


class AbstractExchange(ABC):
    """Abstract base class for all exchange adapters."""
    
    def __init__(self, name: str, api_key: Optional[str] = None, api_secret: Optional[str] = None):
        self.name = name
        self.api_key = api_key
        self.api_secret = api_secret
        self.logger = logging.getLogger(f"exchange.{name}")
        self._rate_limiter = None
        self._session = None
    
    # --- Abstract Methods ---
    
    @abstractmethod
    async def connect(self) -> bool:
        """Initialize connection and authenticate."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection."""
        pass
    
    @abstractmethod
    async def get_markets(self) -> List[MarketInfo]:
        """Get all available markets."""
        pass
    
    @abstractmethod
    async def get_market(self, market_id: str) -> Optional[MarketInfo]:
        """Get specific market info."""
        pass
    
    @abstractmethod
    async def get_ticker(self, market_id: str) -> Dict[str, Decimal]:
        """Get ticker data for market."""
        pass
    
    @abstractmethod
    async def get_orderbook(self, market_id: str, depth: int = 10) -> Dict:
        """Get order book snapshot."""
        pass
    
    @abstractmethod
    async def get_balances(self) -> List[Balance]:
        """Get account balances."""
        pass
    
    @abstractmethod
    async def place_order(
        self,
        market: str,
        side: OrderSide,
        size: Decimal,
        price: Optional[Decimal] = None,
        order_type: OrderType = OrderType.LIMIT
    ) -> Order:
        """Place a new order."""
        pass
    
    @abstractmethod
    async def cancel_order(self, order_id: str, market: str) -> bool:
        """Cancel an existing order."""
        pass
    
    @abstractmethod
    async def get_order(self, order_id: str, market: str) -> Optional[Order]:
        """Get order details."""
        pass
    
    @abstractmethod
    async def get_open_orders(self, market: Optional[str] = None) -> List[Order]:
        """Get all open orders."""
        pass
    
    @abstractmethod
    async def get_fills(self, market: Optional[str] = None, limit: int = 100) -> List[TradeExecution]:
        """Get recent fills/trades."""
        pass
    
    # --- Fees & Pricing ---
    
    @abstractmethod
    def get_fees(self, market: str) -> Tuple[Decimal, Decimal]:
        """Get maker/taker fees. Returns (maker_fee, taker_fee)."""
        pass
    
    def calculate_fee(self, size: Decimal, price: Decimal, is_maker: bool = False, market: str = "") -> Decimal:
        """Calculate trade fee."""
        maker_fee, taker_fee = self.get_fees(market)
        fee_rate = maker_fee if is_maker else taker_fee
        notional = size * price
        return notional * fee_rate
    
    def calculate_net_profit(
        self,
        entry_price: Decimal,
        exit_price: Decimal,
        size: Decimal,
        is_buy_first: bool,
        market: str = ""
    ) -> Decimal:
        """Calculate net profit after fees for round-trip trade."""
        # Entry fee
        entry_fee = self.calculate_fee(size, entry_price, is_maker=False, market=market)
        
        # Exit fee  
        exit_fee = self.calculate_fee(size, exit_price, is_maker=False, market=market)
        
        # Gross profit
        if is_buy_first:
            gross = (exit_price - entry_price) * size
        else:
            gross = (entry_price - exit_price) * size
        
        return gross - entry_fee - exit_fee
    
    # --- Utility Methods ---
    
    def is_connected(self) -> bool:
        """Check if exchange is connected."""
        return self._session is not None
    
    def normalize_price(self, market: str, price: Decimal) -> Decimal:
        """Normalize price to exchange tick size."""
        # Override in subclass for precision handling
        return price
    
    def normalize_size(self, market: str, size: Decimal) -> Decimal:
        """Normalize size to exchange lot size."""
        # Override in subclass for precision handling
        return size
    
    def validate_order_size(self, market: MarketInfo, size: Decimal) -> Tuple[bool, str]:
        """Validate order size constraints."""
        if size <= 0:
            return False, "Size must be positive"
        if size < market.min_size:
            return False, f"Size below minimum {market.min_size}"
        if size > market.max_size:
            return False, f"Size above maximum {market.max_size}"
        return True, ""


class ExchangeManager:
    """Manage multiple exchange connections."""
    
    def __init__(self):
        self._exchanges: Dict[str, AbstractExchange] = {}
        self.logger = logging.getLogger(__name__)
    
    def register(self, exchange: AbstractExchange) -> None:
        """Register an exchange."""
        self._exchanges[exchange.name] = exchange
        self.logger.info(f"Registered exchange: {exchange.name}")
    
    def get(self, name: str) -> Optional[AbstractExchange]:
        """Get exchange by name."""
        return self._exchanges.get(name)
    
    def list_exchanges(self) -> List[str]:
        """List all registered exchanges."""
        return list(self._exchanges.keys())
    
    async def connect_all(self) -> Dict[str, bool]:
        """Connect to all exchanges."""
        results = {}
        for name, exchange in self._exchanges.items():
            try:
                results[name] = await exchange.connect()
            except Exception as e:
                self.logger.error(f"Failed to connect to {name}: {e}")
                results[name] = False
        return results
    
    async def disconnect_all(self) -> None:
        """Disconnect from all exchanges."""
        for exchange in self._exchanges.values():
            try:
                await exchange.disconnect()
            except Exception as e:
                self.logger.error(f"Error disconnecting from {exchange.name}: {e}")
    
    async def get_all_balances(self) -> Dict[str, List[Balance]]:
        """Get balances from all exchanges."""
        balances = {}
        for name, exchange in self._exchanges.items():
            try:
                balances[name] = await exchange.get_balances()
            except Exception as e:
                self.logger.error(f"Failed to get balances from {name}: {e}")
                balances[name] = []
        return balances


# Import for type hints
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    pass
