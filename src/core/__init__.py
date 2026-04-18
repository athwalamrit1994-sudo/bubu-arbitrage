"""Core module for Arbitrage System v2.0."""

from src.core.fee_calculator import (
    FeeCalculator,
    FeeType,
    FeeTier,
    ExchangeFeeStructure,
    TradeCost,
    CostComparison,
    create_kalshi_fee_structure,
    create_polymarket_fee_structure,
    create_binance_fee_structure,
)

__all__ = [
    'FeeCalculator',
    'FeeType',
    'FeeTier',
    'ExchangeFeeStructure',
    'TradeCost',
    'CostComparison',
    'create_kalshi_fee_structure',
    'create_polymarket_fee_structure',
    'create_binance_fee_structure',
]
