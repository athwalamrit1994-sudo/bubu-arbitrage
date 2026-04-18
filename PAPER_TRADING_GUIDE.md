# Paper Trading Guide

## What is Paper Trading?

Paper trading uses **real market data** from Kalshi and Polymarket, but **simulates** trade execution. No real money is at risk.

## How to Run Paper Trading

### Option 1: Quick Start (Demo Data)
```bash
python production_trader.py --interval=60 --max-cycles=10
```
Uses demo data when network unavailable.

### Option 2: Real Data Paper Trading
```bash
# Set API keys
export KALSHI_API_KEY="your-key-here"

# Run paper trading
python production_trader.py --interval=60
```

## What Happens in Paper Mode

1. **Fetches real market data** from exchanges
2. **Detects arbitrage opportunities** in real-time
3. **Simulates trade execution** (no real orders)
4. **Tracks simulated PnL** with fees
5. **Logs all activity** to trading.log

## Paper Trading Verification

Check ```trading.log``` for:
- Market data fetching success
- Arbitrage opportunities detected
- Simulated trades executed
- Profit/loss calculations

## Transitioning to Live Trading

Once paper trading shows consistent profits:

1. Review 1 week of paper trading logs
2. Verify strategy works in current market
3. Start with small capital ($100)
4. Gradually increase position sizes

## Features Available in Paper Mode

- ✅ Real-time market data
- ✅ Arbitrage detection
- ✅ Risk management
- ✅ Circuit breaker
- ✅ Performance metrics
- ❌ Real order execution
- ❌ Actual balance updates

## Safety

Paper trading is **100% safe** - no real money involved.
