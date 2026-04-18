# Bubu Arbitrage Detection Optimizer

Find the optimal algorithm for detecting cross-exchange arbitrage opportunities between Kalshi and Polymarket prediction markets.

## Problem

Given market data from two prediction market exchanges (Kalshi and Polymarket), find profitable arbitrage opportunities where the same event is priced differently.

## Current Approach

The system currently uses:
1. Title similarity matching via SequenceMatcher
2. Fixed 3% minimum spread threshold
3. Simple fee subtraction (10% flat)
4. Manual entity matching bonuses

## Your Task

Write a Python function `find_arbitrage(kalshi_markets, polymarket_markets, config)` that returns a list of opportunities ranked by expected profit.

## Inputs

```python
kalshi_markets: List[{
    "ticker": str,
    "title": str,           # e.g., "yes Lakers win tonight"
    "yes_ask": float,       # 0.0-1.0
    "no_bid": float,        # 0.0-1.0
    "volume_24h": float,
    "status": "active" | "closed"
}]

polymarket_markets: List[{
    "id": str,
    "question": str,        # e.g., "Lakers to win tonight?"
    "slug": str,
    "outcomes": [{"name": "Yes"/"No", "price": float}],
    "volume": str,
    "active": bool
}]

config: Dict with hyperparameters you can tune
```

## Outputs

```python
[
    {
        "kalshi_market": {...},
        "polymarket_market": {...},
        "match_confidence": float,  # 0-1
        "spread": float,            # price difference
        "expected_profit": float,   # after all fees
        "recommended_action": str,  # "BUY_KALSHI_SELL_POLY" or reverse
        "risk_score": float         # 0-1, lower is safer
    },
    ...
]
```

## Optimization Goals

1. **Maximize total expected profit** across all opportunities
2. **Minimize false positives** - trades that lose money when executed
3. **Balance precision vs recall** - don't miss good opportunities, don't recommend bad ones
4. **Account for real fees**:
   - Kalshi: 0.5% trading + 0.5% settlement = 1% total
   - Polymarket: 2% taker fee
5. **Consider liquidity** - low volume markets have higher slippage
6. **Risk-adjusted scoring** - higher confidence = higher position size

## Constraints

- Maximum 20 opportunities returned
- Minimum match_confidence: 0.5
- Must handle missing/corrupted data gracefully
- Must complete in <1 second for 1000 markets

## Scoring

```
Score = Σ(expected_profit) - (false_positives × 0.5) - (missed_opportunities × 0.3)

Where:
- expected_profit = gross_spread - fees - slippage
- false_positives = opportunities recommended that would lose money
- missed_opportunities = ground_truth_profits not found
```

## Key Insights to Consider

1. **Same event, different wording**: "Lakers win" vs "Lakers to win tonight"
2. **Timing matters**: Events at different times are NOT arbitrage
3. **Fees eat profits**: 3% spread → 0% net after 2% + 1% fees
4. **Liquidity risk**: Low volume = can't get fill at displayed price
5. **Settlement timing**: Kalshi settles within hours, PM can take days
6. **Entity extraction**: "Knueppel" in title = "Kon Knueppel" in question

## Examples

**Good Match:**
- Kalshi: "yes Lakers win tonight" (yes_ask: 0.65)
- Polymarket: "Lakers to win tonight?" (Yes: 0.55)
- Spread: 10%, Fees: ~3%, Net: ~7% ✓

**Bad Match (False Positive):**
- Kalshi: "yes Lakers win tonight" (yes_ask: 0.65)
- Polymarket: "Lakers to win championship?" (Yes: 0.55)
- Different events! Should not match ✗
