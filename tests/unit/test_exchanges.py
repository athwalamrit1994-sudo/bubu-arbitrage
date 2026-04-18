"""Unit tests for exchange adapters."""

import pytest
from decimal import Decimal
from datetime import datetime

from src.exchanges.abstract_exchange import (
    AbstractExchange,
    Order,
    OrderSide,
    OrderType,
    OrderStatus,
    MarketInfo,
    Balance,
    TradeExecution,
    ExchangeManager,
)
from src.exchanges.exchange_adapter import (
    KalshiAdapter,
    PolymarketAdapter,
    BinanceAdapter,
)


class TestOrderEnums:
    """Tests for order enums."""

    def test_order_side(self):
        """OrderSide should have buy/sell."""
        assert OrderSide.BUY.value == "buy"
        assert OrderSide.SELL.value == "sell"

    def test_order_type(self):
        """OrderType should have limit/market."""
        assert OrderType.LIMIT.value == "limit"
        assert OrderType.MARKET.value == "market"

    def test_order_status(self):
        """OrderStatus should have expected values."""
        statuses = [s for s in OrderStatus]
        assert OrderStatus.PENDING in statuses
        assert OrderStatus.FILLED in statuses
        assert OrderStatus.CANCELLED in statuses


class TestOrder:
    """Tests for Order dataclass."""

    def test_create_order(self):
        """Should create order."""
        order = Order(
            id="order-123",
            market="market-abc",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            size=Decimal("100"),
            price=Decimal("0.5"),
            status=OrderStatus.PENDING
        )

        assert order.id == "order-123"
        assert order.market == "market-abc"
        assert order.side == OrderSide.BUY
        assert order.size == Decimal("100")


class TestMarketInfo:
    """Tests for MarketInfo."""

    def test_create_market_info(self):
        """Should create market info."""
        info = MarketInfo(
            id="market-123",
            symbol="ABC123",
            status="active",
            min_size=Decimal("1"),
            max_size=Decimal("10000"),
            tick_size=Decimal("0.01"),
            fees={"maker": Decimal("0.001"), "taker": Decimal("0.003")}
        )

        assert info.id == "market-123"
        assert info.fees["maker"] == Decimal("0.001")


class TestBalance:
    """Tests for Balance."""

    def test_create_balance(self):
        """Should create balance."""
        bal = Balance(
            currency="USD",
            available=Decimal("10000"),
            hold=Decimal("1000"),
            total=Decimal("11000")
        )

        assert bal.available == Decimal("10000")


class TestExchangeManager:
    """Tests for ExchangeManager."""

    def setup_method(self):
        """Create fresh manager."""
        self.manager = ExchangeManager()

    def test_register_exchange(self):
        """Should register exchange."""
        exchange = KalshiAdapter()
        self.manager.register(exchange)

        assert "kalshi" in self.manager.list_exchanges()

    def test_get_exchange(self):
        """Should retrieve exchange."""
        exchange = KalshiAdapter()
        self.manager.register(exchange)

        retrieved = self.manager.get("kalshi")
        assert retrieved is exchange

    def test_get_nonexistent(self):
        """Should return None for unknown."""
        assert self.manager.get("unknown") is None

    def test_list_exchanges_empty(self):
        """Should list empty when no exchanges."""
        assert self.manager.list_exchanges() == []


class TestKalshiAdapter:
    """Tests for Kalshi adapter."""

    def test_creation(self):
        """Should create adapter."""
        adapter = KalshiAdapter(api_key="test_key")

        assert adapter.name == "kalshi"
        assert adapter.api_key == "test_key"

    def test_fees(self):
        """Should return Kalshi fees."""
        adapter = KalshiAdapter()
        maker, taker = adapter.get_fees("any_market")

        assert maker == Decimal("0.0")  # No maker fee
        assert taker == Decimal("0.005")  # 0.5%

    def test_calculate_fee(self):
        """Should calculate fee correctly."""
        adapter = KalshiAdapter()
        fee = adapter.calculate_fee(
            size=Decimal("100"),
            price=Decimal("0.5"),
            is_maker=False
        )

        expected = Decimal("100") * Decimal("0.5") * Decimal("0.005")
        assert fee == expected


class TestPolymarketAdapter:
    """Tests for Polymarket adapter."""

    def test_creation(self):
        """Should create adapter."""
        adapter = PolymarketAdapter(api_key="test_key")

        assert adapter.name == "polymarket"

    def test_fees(self):
        """Should return Polymarket fees."""
        adapter = PolymarketAdapter()
        maker, taker = adapter.get_fees("any_market")

        assert maker == Decimal("0.001")  # 0.1%
        assert taker == Decimal("0.003")  # 0.3%


class TestBinanceAdapter:
    """Tests for Binance adapter."""

    def test_creation(self):
        """Should create adapter."""
        adapter = BinanceAdapter(api_key="test_key")

        assert adapter.name == "binance"

    def test_fees(self):
        """Should return Binance fees."""
        adapter = BinanceAdapter()
        maker, taker = adapter.get_fees("any_market")

        assert maker == Decimal("0.001")  # 0.1%
        assert taker == Decimal("0.001")  # 0.1%


class TestNetProfitCalculation:
    """Tests for profit calculations."""

    def test_calculate_net_profit_buy_first(self):
        """Should calculate profit for buy-first round-trip."""
        adapter = KalshiAdapter()
        profit = adapter.calculate_net_profit(
            entry_price=Decimal("0.45"),
            exit_price=Decimal("0.55"),
            size=Decimal("100"),
            is_buy_first=True
        )

        # Gross: (0.55 - 0.45) * 100 = 10
        # Fees: 2 * (100 * 0.5 * 0.005) = 0.5
        # Expected: 9.5
        assert profit == Decimal("9.5")

    def test_calculate_net_profit_sell_first(self):
        """Should calculate profit for sell-first round-trip."""
        adapter = KalshiAdapter()
        profit = adapter.calculate_net_profit(
            entry_price=Decimal("0.55"),
            exit_price=Decimal("0.45"),
            size=Decimal("100"),
            is_buy_first=False
        )

        # Gross positive same as buy-first
        assert profit == Decimal("9.5")

    def test_polymarket_profit(self):
        """Polymarket fees should give different result."""
        adapter = PolymarketAdapter()
        profit = adapter.calculate_net_profit(
            entry_price=Decimal("0.45"),
            exit_price=Decimal("0.55"),
            size=Decimal("100"),
            is_buy_first=True
        )

        # Gross: 10
        # Entry fee (taker): 100 * 0.45 * 0.003 = 0.135
        # Exit fee (taker): 100 * 0.55 * 0.003 = 0.165
        # Total fees: 0.3
        # Expected: 9.7
        assert profit == Decimal("9.7")


class TestAbstractExchangeBase:
    """Tests for AbstractExchange base functionality."""

    def test_validate_order_size(self):
        """Should validate order size."""
        adapter = KalshiAdapter()
        market = MarketInfo(
            id="test",
            symbol="TEST",
            status="active",
            min_size=Decimal("1"),
            max_size=Decimal("100"),
            tick_size=Decimal("0.01"),
            fees={}
        )

        # Valid size
        valid, msg = adapter.validate_order_size(market, Decimal("50"))
        assert valid is True
        assert msg == ""

        # Too small
        invalid, msg = adapter.validate_order_size(market, Decimal("0.5"))
        assert invalid is False
        assert "minimum" in msg

        # Too large
        invalid2, msg2 = adapter.validate_order_size(market, Decimal("200"))
        assert invalid2 is False
        assert "maximum" in msg2

        # Zero
        invalid3, msg3 = adapter.validate_order_size(market, Decimal("0"))
        assert invalid3 is False
        assert "positive" in msg3

    def test_is_connected_default(self):
        """Should return False when not connected."""
        adapter = KalshiAdapter()
        assert adapter.is_connected() is False
