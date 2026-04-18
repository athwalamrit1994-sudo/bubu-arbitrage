"""Unit tests for Fee Calculator v2 module."""

import pytest
from decimal import Decimal
from datetime import datetime

from src.core.fee_calculator import (
    FeeType,
    FeeTier,
    ExchangeFeeStructure,
    TradeCost,
    CostComparison,
    FeeCalculator,
    create_kalshi_fee_structure,
    create_polymarket_fee_structure,
    create_binance_fee_structure,
)


class TestFeeType:
    """Tests for FeeType enum."""

    def test_fee_types(self):
        """Should have all expected fee types."""
        assert FeeType.MAKER.value == "maker"
        assert FeeType.TAKER.value == "taker"
        assert FeeType.WITHDRAWAL.value == "withdrawal"
        assert FeeType.DEPOSIT.value == "deposit"


class TestFeeTier:
    """Tests for FeeTier dataclass."""

    def test_creation(self):
        """Should create fee tier."""
        tier = FeeTier(
            min_volume=Decimal("0"),
            max_volume=Decimal("1000000"),
            maker_fee=Decimal("0.001"),
            taker_fee=Decimal("0.003"),
            description="Standard"
        )

        assert tier.min_volume == Decimal("0")
        assert tier.maker_fee == Decimal("0.001")


class TestExchangeFeeStructure:
    """Tests for ExchangeFeeStructure."""

    def test_creation(self):
        """Should create fee structure."""
        structure = ExchangeFeeStructure(
            exchange_name="test",
            base_maker_fee=Decimal("0.001"),
            base_taker_fee=Decimal("0.003"),
            withdrawal_fees={"USD": Decimal("5")}
        )

        assert structure.exchange_name == "test"
        assert structure.base_taker_fee == Decimal("0.003")


class TestTradeCost:
    """Tests for TradeCost dataclass."""

    def test_creation(self):
        """Should create trade cost."""
        cost = TradeCost(
            entry_fee=Decimal("1"),
            exit_fee=Decimal("2"),
            withdrawal_fee=Decimal("0.5"),
            deposit_fee=Decimal("0"),
            network_fee=Decimal("0.1"),
            funding_cost=Decimal("0"),
            slippage_estimate=Decimal("0.5"),
            total_cost=Decimal("4.1"),
            net_profit=Decimal("10"),
            effective_spread=Decimal("0.01")
        )

        assert cost.total_cost == Decimal("4.1")
        assert cost.net_profit == Decimal("10")


class TestFeeCalculator:
    """Tests for FeeCalculator."""

    def setup_method(self):
        """Create calculator with test data."""
        self.calc = FeeCalculator()
        self.calc.register_exchange(create_kalshi_fee_structure())
        self.calc.register_exchange(create_polymarket_fee_structure())
        self.calc.register_exchange(create_binance_fee_structure())

    def test_register_exchange(self):
        """Should register fee structure."""
        structure = self.calc.get_fee_structure("kalshi")
        assert structure is not None
        assert structure.exchange_name == "kalshi"

    def test_get_fee_structure_not_found(self):
        """Should return None for unknown."""
        assert self.calc.get_fee_structure("unknown") is None

    def test_calculate_trade_fee_kalshi_taker(self):
        """Should calculate Kalshi taker fee."""
        fee = self.calc.calculate_trade_fee(
            exchange="kalshi",
            size=Decimal("100"),
            price=Decimal("0.5"),
            is_maker=False
        )

        # 100 * 0.5 * 0.005 = 0.25
        assert fee == Decimal("0.25")

    def test_calculate_trade_fee_kalshi_maker(self):
        """Should calculate Kalshi maker fee (free)."""
        fee = self.calc.calculate_trade_fee(
            exchange="kalshi",
            size=Decimal("100"),
            price=Decimal("0.5"),
            is_maker=True
        )

        # 100 * 0.5 * 0.0 = 0.0
        assert fee == Decimal("0")

    def test_calculate_trade_fee_polymarket(self):
        """Should calculate Polymarket fee."""
        fee = self.calc.calculate_trade_fee(
            exchange="polymarket",
            size=Decimal("100"),
            price=Decimal("0.5"),
            is_maker=False
        )

        # 100 * 0.5 * 0.003 = 0.15
        assert fee == Decimal("0.15")

    def test_calculate_roundtrip_cost(self):
        """Should calculate roundtrip cost."""
        cost = self.calc.calculate_roundtrip_cost(
            buy_exchange="kalshi",
            sell_exchange="polymarket",
            size=Decimal("100"),
            entry_price=Decimal("0.45"),
            exit_price=Decimal("0.55"),
            include_transfer=False
        )

        # Entry fee (Kalshi): 100 * 0.45 * 0.005 = 0.225
        # Exit fee (Polymarket): 100 * 0.55 * 0.003 = 0.165
        # Total fees: ~0.39
        assert cost.entry_fee == Decimal("0.225")
        assert cost.exit_fee == Decimal("0.165")
        assert cost.total_cost > 0

    def test_is_profitable_true(self):
        """Should detect profitable trade."""
        is_profit, cost = self.calc.is_profitable(
            buy_exchange="kalshi",
            sell_exchange="polymarket",
            size=Decimal("100"),
            entry_price=Decimal("0.45"),
            exit_price=Decimal("0.55"),
            min_profit_threshold=Decimal("0.01")
        )

        # Spread: (0.55 - 0.45) * 100 = 10
        # Fees: ~0.39
        # Net profit: ~9.6
        assert is_profit is True
        assert cost.net_profit > 0

    def test_is_profitable_false(self):
        """Should detect unprofitable trade."""
        is_profit, cost = self.calc.is_profitable(
            buy_exchange="kalshi",
            sell_exchange="polymarket",
            size=Decimal("100"),
            entry_price=Decimal("0.50"),
            exit_price=Decimal("0.50"),  # No spread
            min_profit_threshold=Decimal("0.01")
        )

        # Spread: 0, fees > 0
        assert is_profit is False
        assert cost.net_profit < 0

    def test_compare_exchanges(self):
        """Should compare exchange costs."""
        comparison = self.calc.compare_exchanges(
            exchange_a="kalshi",
            exchange_b="polymarket",
            market="TEST",
            size=Decimal("100"),
            price=Decimal("0.5")
        )

        # Kalshi: 100 * 0.5 * 0.005 = 0.25
        # Polymarket: 100 * 0.5 * 0.003 = 0.15
        # Polymarket cheaper
        assert comparison.cheaper_exchange == "polymarket"

    def test_binance_volume_tier(self):
        """Should apply volume tier discount."""
        fee = self.calc.calculate_trade_fee(
            exchange="binance",
            size=Decimal("100"),
            price=Decimal("0.5"),
            is_maker=False,
            volume_30d=Decimal("15000000")  # VIP 1 tier
        )

        # VIP 1: 0.09% instead of 0.1%
        # 100 * 0.5 * 0.0009 = 0.045
        assert fee == Decimal("0.045")

    def test_get_fee_report(self):
        """Should generate fee report."""
        # Run some calculations
        self.calc.calculate_trade_fee("kalshi", Decimal("100"), Decimal("0.5"))
        self.calc.calculate_trade_fee("polymarket", Decimal("100"), Decimal("0.5"))

        report = self.calc.get_fee_report()

        assert report["total_calculations"] == 2
        assert "kalshi" in report["by_exchange"] or "polymarket" in report["by_exchange"]


class TestPreconfiguredStructures:
    """Tests for pre-configured fee structures."""

    def test_kalshi_structure(self):
        """Should have correct Kalshi fees."""
        structure = create_kalshi_fee_structure()

        assert structure.exchange_name == "kalshi"
        assert structure.base_maker_fee == Decimal("0.0")
        assert structure.base_taker_fee == Decimal("0.005")

    def test_polymarket_structure(self):
        """Should have correct Polymarket fees."""
        structure = create_polymarket_fee_structure()

        assert structure.exchange_name == "polymarket"
        assert structure.base_maker_fee == Decimal("0.001")
        assert structure.base_taker_fee == Decimal("0.003")

    def test_binance_structure(self):
        """Should have correct Binance fees with tiers."""
        structure = create_binance_fee_structure()

        assert structure.exchange_name == "binance"
        assert len(structure.tiers) == 3
        assert structure.tiers[0].maker_fee == Decimal("0.001")
        assert structure.tiers[2].max_volume is None  # Highest tier

    def test_binance_bnb_discount(self):
        """Should have BNB discount enabled."""
        structure = create_binance_fee_structure()

        assert structure.fee_discount_token == "BNB"
        assert structure.fee_discount_rate == Decimal("0.25")
