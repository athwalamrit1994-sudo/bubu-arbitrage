"""Fee Calculator v2 for Arbitrage System."""

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Callable
from enum import Enum


class FeeType(Enum):
    """Types of trading fees."""
    MAKER = "maker"
    TAKER = "taker"
    WITHDRAWAL = "withdrawal"
    DEPOSIT = "deposit"
    NETWORK = "network"
    SPREAD = "spread"
    SLIPPAGE = "slippage"
    FUNDING = "funding"


class TierType(Enum):
    """Volume tier types."""
    MONTHLY_VOLUME = "monthly_volume"
    MAKER_VOLUME = "maker_volume"
    TAKER_VOLUME = "taker_volume"
    HOLDING = "holding"


@dataclass
class FeeTier:
    """Fee tier configuration."""
    min_volume: Decimal
    max_volume: Optional[Decimal]
    maker_fee: Decimal
    taker_fee: Decimal
    description: str = ""


@dataclass
class ExchangeFeeStructure:
    """Complete fee structure for an exchange."""
    exchange_name: str
    base_maker_fee: Decimal
    base_taker_fee: Decimal
    tiers: List[FeeTier] = field(default_factory=list)
    withdrawal_fees: Dict[str, Decimal] = field(default_factory=dict)
    deposit_fees: Dict[str, Decimal] = field(default_factory=dict)
    min_withdrawal: Dict[str, Decimal] = field(default_factory=dict)
    network_fees: Dict[str, Decimal] = field(default_factory=dict)
    funding_rate: Optional[Decimal] = None  # For perpetuals
    fee_discount_token: Optional[str] = None
    fee_discount_rate: Decimal = Decimal("0")


@dataclass
class TradeCost:
    """Complete cost breakdown for a trade."""
    entry_fee: Decimal
    exit_fee: Decimal
    withdrawal_fee: Decimal
    deposit_fee: Decimal
    network_fee: Decimal
    funding_cost: Decimal
    slippage_estimate: Decimal
    total_cost: Decimal
    net_profit: Decimal
    effective_spread: Decimal


@dataclass
class CostComparison:
    """Cost comparison between two exchanges."""
    exchange_a: str
    exchange_b: str
    market: str
    size: Decimal
    price: Decimal
    cost_a: TradeCost
    cost_b: TradeCost
    cheaper_exchange: str
    cost_difference: Decimal
    pct_difference: Decimal


class FeeCalculator:
    """Advanced fee calculator with tier support."""
    
    def __init__(self):
        self.logger = logging.getLogger("fee_calculator")
        self._fee_structures: Dict[str, ExchangeFeeStructure] = {}
        self._volume_tracker: Dict[str, Decimal] = {}
        self._fee_history: List[Dict] = []
        self._max_history = 10000
    
    def register_exchange(self, structure: ExchangeFeeStructure) -> None:
        """Register fee structure for an exchange."""
        self._fee_structures[structure.exchange_name] = structure
        self.logger.info(f"Registered fee structure for {structure.exchange_name}")
    
    def get_fee_structure(self, exchange: str) -> Optional[ExchangeFeeStructure]:
        """Get fee structure for exchange."""
        return self._fee_structures.get(exchange)
    
    def get_applicable_tier(
        self,
        exchange: str,
        volume_30d: Optional[Decimal] = None
    ) -> FeeTier:
        """Get applicable fee tier based on volume."""
        structure = self._fee_structures.get(exchange)
        if not structure:
            return FeeTier(
                min_volume=Decimal("0"),
                max_volume=None,
                maker_fee=Decimal("0.001"),
                taker_fee=Decimal("0.003")
            )
        
        if not volume_30d or not structure.tiers:
            return FeeTier(
                min_volume=Decimal("0"),
                max_volume=None,
                maker_fee=structure.base_maker_fee,
                taker_fee=structure.base_taker_fee
            )
        
        # Find matching tier
        for tier in structure.tiers:
            if volume_30d >= tier.min_volume:
                if tier.max_volume is None or volume_30d < tier.max_volume:
                    return tier
        
        # Return highest tier
        return structure.tiers[-1] if structure.tiers else FeeTier(
            min_volume=Decimal("0"),
            max_volume=None,
            maker_fee=structure.base_maker_fee,
            taker_fee=structure.base_taker_fee
        )
    
    def calculate_trade_fee(
        self,
        exchange: str,
        size: Decimal,
        price: Decimal,
        is_maker: bool = False,
        volume_30d: Optional[Decimal] = None
    ) -> Decimal:
        """Calculate single trade fee."""
        tier = self.get_applicable_tier(exchange, volume_30d)
        fee_rate = tier.maker_fee if is_maker else tier.taker_fee
        
        # Check for fee discount
        structure = self._fee_structures.get(exchange)
        if structure and structure.fee_discount_rate > 0:
            fee_rate = fee_rate * (Decimal("1") - structure.fee_discount_rate)
        
        notional = size * price
        fee = notional * fee_rate
        
        # Log fee calculation
        self._log_fee_calculation(
            exchange, FeeType.MAKER if is_maker else FeeType.TAKER,
            size, price, fee
        )
        
        return fee
    
    def calculate_withdrawal_fee(
        self,
        exchange: str,
        asset: str,
        amount: Decimal
    ) -> Decimal:
        """Calculate withdrawal fee."""
        structure = self._fee_structures.get(exchange)
        if not structure:
            return Decimal("0")
        
        base_fee = structure.withdrawal_fees.get(asset, Decimal("0"))
        network_fee = structure.network_fees.get(asset, Decimal("0"))
        
        total = base_fee + network_fee
        
        self._log_fee_calculation(
            exchange, FeeType.WITHDRAWAL, amount, Decimal("1"), total
        )
        
        return total
    
    def calculate_deposit_fee(
        self,
        exchange: str,
        asset: str,
        amount: Decimal
    ) -> Decimal:
        """Calculate deposit fee."""
        structure = self._fee_structures.get(exchange)
        if not structure:
            return Decimal("0")
        
        fee = structure.deposit_fees.get(asset, Decimal("0"))
        
        self._log_fee_calculation(
            exchange, FeeType.DEPOSIT, amount, Decimal("1"), fee
        )
        
        return fee
    
    def calculate_roundtrip_cost(
        self,
        buy_exchange: str,
        sell_exchange: str,
        size: Decimal,
        entry_price: Decimal,
        exit_price: Decimal,
        asset: str = "USD",
        is_maker_entry: bool = False,
        is_maker_exit: bool = False,
        include_transfer: bool = True,
        volume_30d: Optional[Decimal] = None,
        slippage_estimate: Decimal = Decimal("0.001")
    ) -> TradeCost:
        """
        Calculate complete cost for roundtrip arbitrage trade.
        Buy on exchange A, sell on exchange B.
        """
        # Entry fee
        entry_fee = self.calculate_trade_fee(
            buy_exchange, size, entry_price, is_maker_entry, volume_30d
        )
        
        # Exit fee
        exit_fee = self.calculate_trade_fee(
            sell_exchange, size, exit_price, is_maker_exit, volume_30d
        )
        
        # Transfer fees (if moving funds between exchanges)
        withdrawal_fee = Decimal("0")
        deposit_fee = Decimal("0")
        network_fee = Decimal("0")
        
        if include_transfer:
            withdrawal_fee = self.calculate_withdrawal_fee(buy_exchange, asset, size)
            deposit_fee = self.calculate_deposit_fee(sell_exchange, asset, size)
            network_fee = self._estimate_network_fee(asset)
        
        # Funding cost (perpetual/futures)
        funding_cost = self._estimate_funding_cost(
            sell_exchange, size, exit_price
        )
        
        # Slippage estimate
        slippage = (entry_price + exit_price) / 2 * size * slippage_estimate
        
        total_cost = (
            entry_fee + exit_fee + withdrawal_fee +
            deposit_fee + network_fee + funding_cost + slippage
        )
        
        gross_profit = (exit_price - entry_price) * size
        net_profit = gross_profit - total_cost
        
        # Effective spread after costs
        if entry_price > 0:
            effective_spread = (net_profit / (size * entry_price))
        else:
            effective_spread = Decimal("0")
        
        return TradeCost(
            entry_fee=entry_fee,
            exit_fee=exit_fee,
            withdrawal_fee=withdrawal_fee,
            deposit_fee=deposit_fee,
            network_fee=network_fee,
            funding_cost=funding_cost,
            slippage_estimate=slippage,
            total_cost=total_cost,
            net_profit=net_profit,
            effective_spread=effective_spread
        )
    
    def compare_exchanges(
        self,
        exchange_a: str,
        exchange_b: str,
        market: str,
        size: Decimal,
        price: Decimal,
        volume_30d_a: Optional[Decimal] = None,
        volume_30d_b: Optional[Decimal] = None
    ) -> CostComparison:
        """Compare costs between two exchanges."""
        cost_a = TradeCost(
            entry_fee=self.calculate_trade_fee(
                exchange_a, size, price, False, volume_30d_a
            ),
            exit_fee=Decimal("0"),
            withdrawal_fee=Decimal("0"),
            deposit_fee=Decimal("0"),
            network_fee=Decimal("0"),
            funding_cost=Decimal("0"),
            slippage_estimate=Decimal("0"),
            total_cost=Decimal("0"),
            net_profit=Decimal("0"),
            effective_spread=Decimal("0")
        )
        cost_a.total_cost = cost_a.entry_fee
        
        cost_b = TradeCost(
            entry_fee=self.calculate_trade_fee(
                exchange_b, size, price, False, volume_30d_b
            ),
            exit_fee=Decimal("0"),
            withdrawal_fee=Decimal("0"),
            deposit_fee=Decimal("0"),
            network_fee=Decimal("0"),
            funding_cost=Decimal("0"),
            slippage_estimate=Decimal("0"),
            total_cost=Decimal("0"),
            net_profit=Decimal("0"),
            effective_spread=Decimal("0")
        )
        cost_b.total_cost = cost_b.entry_fee
        
        cheaper = exchange_a if cost_a.total_cost < cost_b.total_cost else exchange_b
        diff = abs(cost_a.total_cost - cost_b.total_cost)
        pct_diff = diff / price / size if price > 0 and size > 0 else Decimal("0")
        
        return CostComparison(
            exchange_a=exchange_a,
            exchange_b=exchange_b,
            market=market,
            size=size,
            price=price,
            cost_a=cost_a,
            cost_b=cost_b,
            cheaper_exchange=cheaper,
            cost_difference=diff,
            pct_difference=pct_diff
        )
    
    def is_profitable(
        self,
        buy_exchange: str,
        sell_exchange: str,
        size: Decimal,
        entry_price: Decimal,
        exit_price: Decimal,
        min_profit_threshold: Decimal = Decimal("0.001")
    ) -> Tuple[bool, TradeCost]:
        """Check if arbitrage is profitable after all costs."""
        cost = self.calculate_roundtrip_cost(
            buy_exchange, sell_exchange, size,
            entry_price, exit_price
        )
        
        is_profitable = cost.net_profit > 0 and cost.effective_spread >= min_profit_threshold
        
        return is_profitable, cost
    
    def _estimate_network_fee(self, asset: str) -> Decimal:
        """Estimate network transfer fee."""
        # Simplified - would come from config or API
        estimates = {
            "USD": Decimal("0"),
            "USDC": Decimal("5"),
            "USDT": Decimal("10"),
            "ETH": Decimal("0.001"),
            "BTC": Decimal("0.0001"),
        }
        return estimates.get(asset.upper(), Decimal("0"))
    
    def _estimate_funding_cost(
        self,
        exchange: str,
        size: Decimal,
        price: Decimal
    ) -> Decimal:
        """Estimate funding cost for position."""
        structure = self._fee_structures.get(exchange)
        if not structure or not structure.funding_rate:
            return Decimal("0")
        
        notional = size * price
        # Daily funding cost
        return notional * structure.funding_rate
    
    def _log_fee_calculation(
        self,
        exchange: str,
        fee_type: FeeType,
        size: Decimal,
        price: Decimal,
        fee: Decimal
    ) -> None:
        """Log fee calculation for audit."""
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "exchange": exchange,
            "fee_type": fee_type.value,
            "size": float(size),
            "price": float(price),
            "fee": float(fee)
        }
        
        self._fee_history.append(entry)
        
        if len(self._fee_history) > self._max_history:
            self._fee_history.pop(0)
    
    def get_fee_report(
        self,
        exchange: Optional[str] = None,
        fee_type: Optional[FeeType] = None,
        start_time: Optional[datetime] = None
    ) -> Dict:
        """Generate fee report for analysis."""
        filtered = self._fee_history
        
        if exchange:
            filtered = [e for e in filtered if e["exchange"] == exchange]
        
        if fee_type:
            filtered = [e for e in filtered if e["fee_type"] == fee_type.value]
        
        if start_time:
            filtered = [
                e for e in filtered
                if datetime.fromisoformat(e["timestamp"]) >= start_time
            ]
        
        total_fees = sum(e["fee"] for e in filtered)
        
        return {
            "total_calculations": len(filtered),
            "total_fees": total_fees,
            "by_exchange": self._group_by_exchange(filtered),
            "by_fee_type": self._group_by_type(filtered)
        }
    
    def _group_by_exchange(self, entries: List[Dict]) -> Dict[str, float]:
        """Group fees by exchange."""
        result = {}
        for e in entries:
            ex = e["exchange"]
            result[ex] = result.get(ex, 0) + e["fee"]
        return result
    
    def _group_by_type(self, entries: List[Dict]) -> Dict[str, float]:
        """Group fees by type."""
        result = {}
        for e in entries:
            ft = e["fee_type"]
            result[ft] = result.get(ft, 0) + e["fee"]
        return result


# Pre-configured fee structures for common exchanges

def create_kalshi_fee_structure() -> ExchangeFeeStructure:
    """Kalshi fee structure - 0% maker, 0.5% taker."""
    return ExchangeFeeStructure(
        exchange_name="kalshi",
        base_maker_fee=Decimal("0.0"),
        base_taker_fee=Decimal("0.005"),
        tiers=[],  # No volume tiers
        withdrawal_fees={"USD": Decimal("0")},
        deposit_fees={"USD": Decimal("0")}
    )


def create_polymarket_fee_structure() -> ExchangeFeeStructure:
    """Polymarket fee structure - 0.1% maker, 0.3% taker."""
    return ExchangeFeeStructure(
        exchange_name="polymarket",
        base_maker_fee=Decimal("0.001"),
        base_taker_fee=Decimal("0.003"),
        tiers=[],  # Can add volume tiers
        withdrawal_fees={"USDC": Decimal("0")},
        deposit_fees={"USDC": Decimal("0")}
    )


def create_binance_fee_structure() -> ExchangeFeeStructure:
    """Binance fee structure with BNB discount."""
    return ExchangeFeeStructure(
        exchange_name="binance",
        base_maker_fee=Decimal("0.001"),
        base_taker_fee=Decimal("0.001"),
        tiers=[
            FeeTier(
                min_volume=Decimal("0"),
                max_volume=Decimal("10000000"),
                maker_fee=Decimal("0.001"),
                taker_fee=Decimal("0.001"),
                description="Regular"
            ),
            FeeTier(
                min_volume=Decimal("10000000"),
                max_volume=Decimal("50000000"),
                maker_fee=Decimal("0.0009"),
                taker_fee=Decimal("0.0009"),
                description="VIP 1"
            ),
            FeeTier(
                min_volume=Decimal("50000000"),
                max_volume=None,
                maker_fee=Decimal("0.0008"),
                taker_fee=Decimal("0.0008"),
                description="VIP 2+"
            )
        ],
        withdrawal_fees={"USDT": Decimal("1"), "USDC": Decimal("1")},
        deposit_fees={},
        fee_discount_token="BNB",
        fee_discount_rate=Decimal("0.25")  # 25% off with BNB
    )
