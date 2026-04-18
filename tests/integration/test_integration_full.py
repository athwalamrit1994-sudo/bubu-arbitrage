"""Full Integration Test v2.0 for Arbitrage System."""

import asyncio
import pytest
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

# Core imports
from src.config.models import AppConfig, DatabaseConfig, LoggingConfig
from src.core.fee_calculator import (
    FeeCalculator, create_kalshi_fee_structure, create_polymarket_fee_structure
)
from src.db.models import Trade, Position, PnLSnapshot, Base, Venue, TradeSide, TradeStatus

# Create test database connection
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

TEST_ENGINE = create_engine('sqlite:///:memory:')
SessionLocal = sessionmaker(bind=TEST_ENGINE)

# Exchange imports
from src.exchanges.abstract_exchange import (
    AbstractExchange, Order as ExchangeOrder, OrderSide, OrderType, OrderStatus
)
from src.exchanges.exchange_adapter import KalshiAdapter, PolymarketAdapter

# Execution imports
from src.execution.orderbook import OrderBook, AggregatedBook
from src.execution.arb_detector import ArbDetector, ArbOpportunity
from src.execution.engine import ExecutionEngine, ExecutionMode, ExecutionStatus

# Risk imports
from src.risk.manager import RiskManager, RiskLimits, CircuitBreaker, RiskLevel

# Monitoring imports
from src.monitoring.dashboard import MetricsCollector, AlertManager

# Integration imports
from src.integrations.trading_bot import (
    ProductionTradingBot, TradingBotConfig, TradingBotFactory, ExecutionMode
)


class MockExchange(AbstractExchange):
    """Mock exchange for testing."""
    
    def __init__(self, name: str, prices: dict = None):
        super().__init__(name, "test_key", "test_secret")
        self._prices = prices or {}
        self._orders = []
        self._order_book = None
    
    async def get_tickers(self):
        return [{"market": k, "last_price": v} for k, v in self._prices.items()]
    
    async def get_order_book(self, market: str, depth: int = 10):
        from src.execution.orderbook import OrderBook
        
        base_price = self._prices.get(market, Decimal("0.5"))
        
        bids = []
        asks = []
        for i in range(5):
            bids.append((base_price - Decimal("0.01") * (i+1), Decimal("100")))
            asks.append((base_price + Decimal("0.01") * (i+1), Decimal("100")))
        
        return OrderBook(market, bids, asks)
    
    async def place_order(self, market: str, side: OrderSide, size: Decimal, 
                         price: Decimal, order_type: OrderType = OrderType.LIMIT):
        order = ExchangeOrder(
            id=str(uuid4()),
            market=market,
            side=side,
            order_type=order_type,
            size=size,
            price=price,
            status=OrderStatus.OPEN
        )
        self._orders.append(order)
        return order
    
    async def cancel_order(self, order_id: str, market: str = None):
        self._orders = [o for o in self._orders if o.id != order_id]
        return True
    
    async def cancel_all_orders(self, market: str = None):
        self._orders.clear()
        return True
    
    async def get_balances(self):
        return [{"currency": "USD", "available": "10000", "hold": "0"}]
    
    async def get_available_markets(self):
        return list(self._prices.keys())


@pytest.fixture
def setup_database():
    """Setup test database."""
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)


@pytest.fixture
def fee_calculator():
    """Create fee calculator with exchange configs."""
    calc = FeeCalculator()
    calc.register_exchange(create_kalshi_fee_structure())
    calc.register_exchange(create_polymarket_fee_structure())
    return calc


@pytest.fixture
def mock_exchanges():
    """Create mock exchanges."""
    # Kalshi: lower prices
    kalshi = MockExchange("kalshi", {
        "btc-usd": Decimal("0.45"),
        "eth-usd": Decimal("0.30")
    })
    
    # Polymarket: higher prices  
    polymarket = MockExchange("polymarket", {
        "btc-usd": Decimal("0.55"),
        "eth-usd": Decimal("0.35")
    })
    
    return {"kalshi": kalshi, "polymarket": polymarket}


class TestFullPipeline:
    """Full end-to-end integration tests."""
    
    def test_config_system(self):
        """Test configuration loading."""
        config = AppConfig(
            app_name="TestBot"
        )
        
        assert config.app_name == "TestBot"
        assert config.version == "1.0.0"
        print("✅ Configuration system: PASS")
    
    def test_fee_calculation(self, fee_calculator):
        """Test fee calculation across exchanges."""
        # Calculate fees
        kalshi_fee = fee_calculator.calculate_trade_fee(
            "kalshi", Decimal("100"), Decimal("0.5"), is_maker=False
        )
        assert kalshi_fee > 0
        
        poly_fee = fee_calculator.calculate_trade_fee(
            "polymarket", Decimal("100"), Decimal("0.5"), is_maker=False
        )
        assert poly_fee > 0
        
        # Verify roundtrip cost
        cost = fee_calculator.calculate_roundtrip_cost(
            "kalshi", "polymarket", Decimal("100"),
            Decimal("0.45"), Decimal("0.55")
        )
        assert cost.net_profit > 0
        
        print("✅ Fee calculation: PASS")
    
    def test_orderbook_aggregation(self, mock_exchanges):
        """Test order book aggregation."""
        agg_book = AggregatedBook("btc-usd")
        
        for name, exchange in mock_exchanges.items():
            asyncio.run(self._add_exchange_orderbook(agg_book, exchange, name))
        
        best_bid, best_ask = agg_book.get_best_prices()
        assert best_bid is not None
        assert best_ask is not None
        assert best_bid < best_ask  # Positive spread
        
        print("✅ Order book aggregation: PASS")
    
    async def _add_exchange_orderbook(self, agg_book, exchange, name):
        """Helper to add exchange order book."""
        order_book = await exchange.get_order_book("btc-usd")
        agg_book.add_book(name, order_book)
    
    def test_arbitrage_detection(self, fee_calculator, mock_exchanges):
        """Test arbitrage opportunity detection."""
        detector = ArbDetector(
            min_spread_pct=Decimal("0.01"),
            calculator=fee_calculator
        )
        
        # Create order books for both exchanges
        exchange_books = {}
        for name, exchange in mock_exchanges.items():
            order_book = asyncio.run(exchange.get_order_book("btc-usd"))
            exchange_books[f"{exchange.name}:btc-usd"] = order_book
        
        # Scan for opportunities
        opportunities = detector.scan_cross_exchange(exchange_books)
        
        assert len(opportunities) > 0
        opp = opportunities[0]
        assert opp.net_profit > 0
        assert opp.buy_exchange == "kalshi"
        assert opp.sell_exchange == "polymarket"
        
        print("✅ Arbitrage detection: PASS")
    
    def test_risk_management(self):
        """Test risk management limits."""
        limits = RiskLimits(
            max_position_size=Decimal("5000"),
            max_daily_loss=Decimal("100")
        )
        
        risk = RiskManager(limits)
        
        # Should allow trade under limit
        can_trade, reason = risk.can_execute("btc", "kalshi", Decimal("1000"))
        assert can_trade is True
        
        # Should block trade over limit
        can_trade, reason = risk.can_execute("btc", "kalshi", Decimal("10000"))
        assert can_trade is False
        assert "exceeds" in reason
        
        # Test circuit breaker
        cb = CircuitBreaker(max_failures=3)
        assert cb.is_open is False
        cb.record_failure()
        cb.record_failure()
        assert cb.is_open is False
        cb.record_failure()
        assert cb.is_open is True
        
        print("✅ Risk management: PASS")
    
    def test_execution_engine(self, mock_exchanges):
        """Test execution engine."""
        engine = ExecutionEngine(mode=ExecutionMode.DRY_RUN)
        
        for name, exchange in mock_exchanges.items():
            engine.register_exchange(name, exchange)
        
        assert len(engine._exchanges) == 2
        assert engine.mode == ExecutionMode.DRY_RUN
        assert engine._circuit_open is False
        
        stats = engine.get_stats()
        assert stats["mode"] == "DRY_RUN"
        assert stats["total_executions"] == 0
        
        print("✅ Execution engine: PASS")
    
    def test_monitoring_dashboard(self):
        """Test monitoring and metrics."""
        metrics = MetricsCollector()
        
        # Record trades
        metrics.record_trade(
            success=True,
            exchange="kalshi",
            market="btc-usd",
            pnl=Decimal("10"),
            latency_ms=50.0,
            spread=Decimal("0.02")
        )
        
        summary = metrics.get_trade_summary(24)
        assert summary["total_trades"] == 1
        assert summary["success_rate"] == 1.0
        
        # Test alerts
        alerts = AlertManager()
        alerts.alert("warning", "Test alert")
        recent = alerts.get_recent_alerts(1)
        assert len(recent) == 1
        assert recent[0]["level"] == "warning"
        
        print("✅ Monitoring dashboard: PASS")
    
    def test_trading_bot_factory(self):
        """Test trading bot factory."""
        # Create dry-run bot
        dry_bot = TradingBotFactory.create_dry_run_bot()
        assert dry_bot.config.mode == ExecutionMode.DRY_RUN
        
        # Create paper trading bot
        paper_bot = TradingBotFactory.create_paper_trading_bot()
        assert paper_bot.config.mode == ExecutionMode.PAPER_TRADING
        
        # Create live bot
        live_bot = TradingBotFactory.create_live_bot(require_confirmation=False)
        assert live_bot.config.mode == ExecutionMode.LIVE_TRADING
        
        print("✅ Trading bot factory: PASS")
    
    def test_full_integration(self, fee_calculator, mock_exchanges):
        """Full end-to-end integration test."""
        print("\n--- Full Integration Test ---")
        
        # 1. Create production bot
        bot = TradingBotFactory.create_dry_run_bot()
        bot.setup_arbitrage_detection(min_spread_pct=Decimal("0.01"))
        
        # 2. Register exchanges
        for name, exchange in mock_exchanges.items():
            bot.register_exchange(name, exchange)
        
        assert len(bot._exchanges) == 2
        print("✓ Bot initialized with 2 exchanges")
        
        # 3. Create order books
        exchange_books = {}
        for name, exchange in mock_exchanges.items():
            loop = asyncio.new_event_loop()
            order_book = loop.run_until_complete(exchange.get_order_book("btc-usd"))
            loop.close()
            exchange_books[f"{exchange.name}:btc-usd"] = order_book
        
        print("✓ Order books fetched")
        
        # 4. Detect arbitrage opportunities
        opportunities = bot.arb_detector.scan_cross_exchange(exchange_books)
        
        assert len(opportunities) > 0
        print(f"✓ Found {len(opportunities)} arbitrage opportunities")
        
        # 5. Verify risk checks
        opp = opportunities[0]
        can_trade, reason = bot.risk_manager.can_execute(
            opp.market, opp.buy_exchange, opp.estimated_size
        )
        assert can_trade is True
        print("✓ Risk checks passed")
        
        # 6. Calculate fees
        cost = fee_calculator.calculate_roundtrip_cost(
            opp.buy_exchange, opp.sell_exchange,
            Decimal("100"), opp.buy_price, opp.sell_price
        )
        assert cost.net_profit > 0
        print(f"✓ Net profit: ${cost.net_profit:.2f}")
        
        # 7. Get bot stats
        stats = bot.get_stats()
        assert stats["mode"] == "DRY_RUN"
        assert stats["running"] is False
        print("✓ Stats retrieval working")
        
        print("\n🎉 Full Integration Test: PASS")
        print("=" * 50)
    
    def test_database_integration(self, setup_database):
        """Test database operations."""
        session = SessionLocal()
        
        # Create trade
        trade = Trade(
            exchange_a=Venue.KALSHI,
            exchange_b=Venue.POLYMARKET,
            market_a="btc-usd",
            market_b="btc-usd",
            side_a=TradeSide.BUY,
            side_b=TradeSide.SELL,
            price_a=0.45,
            price_b=0.55,
            quantity=100,
            expected_profit=10.0,
            status=TradeStatus.EXECUTED
        )
        
        session.add(trade)
        session.commit()
        session.refresh(trade)
        
        # Verify
        saved = session.query(Trade).filter_by(id=trade.id).first()
        assert saved is not None
        assert saved.exchange_a == Venue.KALSHI
        assert saved.expected_profit == 10.0
        
        session.close()
        print("✅ Database integration: PASS")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
