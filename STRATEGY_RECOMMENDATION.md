# Cross-Exchange Arbitrage Strategy Recommendation

## Executive Summary

**Current Situation:** Kalshi and Polymarket have fundamentally different market structures and data availability, making direct arbitrage challenging.

**Expert Assessment:** Direct price arbitrage between these exchanges is **not feasible** due to:
1. Different market structures (Kalshi binary vs Polymarket binary)
2. Price data availability issues (Polymarket requires API auth)
3. Event mismatch (different questions/structure)
4. High execution costs vs potential returns

**Recommended Approach:** Focus on **indirect arbitrage strategies** and **arbitrage within each exchange** first.

---

## Root Cause Analysis

### Problem 1: Market Structure Mismatch
| Aspect | Kalshi | Polymarket |
|--------|--------|------------|
| Structure | Binary markets (YES/NO) | Binary markets (YES/NO) |
| **Key Difference** | Single outcome per market | Multiple outcomes per market |
| **Data Source** | REST API ✅ | GraphQL + CSV 📉 |
| **Price Data** | Real-time ✅ | Requires auth ⚠️ |
| **Event Types** | Sports, politics | Sports, politics, pop culture |

### Problem 2: Price Data Availability
```
Kalshi:     API → Real-time prices ✓
Polymarket: CSV → Historical data only ✗
            API   → Requires authentication ✗
```

### Problem 3: Event Semantics
- Kalshi: "Will X win?" → Single YES/NO outcome
- Polymarket: "Will X or Y win?" → Multiple markets needed

**Example:**
- Kalshi: Single market "Will Luka Dončić win MVP?"
- Polymarket: Multiple markets: "Luka Dončić MVP", "Joel Embiid MVP", etc.

### Problem 4: Transaction Costs
- Each trade incurs fees
- Must execute on both exchanges simultaneously
- Price moves between order placement and execution

---

## Recommended Strategies (Priority Order)

### Strategy 1: **Within-Exchange Arbitrage** ✅ **RECOMMENDED**

**Concept:** Find arbitrage between related markets ON THE SAME EXCHANGE.

**Example (Kalshi):**
- Market A: "Will Lakers win AND Curry score 30+?" (Price: $0.45)
- Market B: "Will Lakers win?" (Price: $0.35)
- Market C: "Will Curry score 30+?" (Price: $0.40)

**Arbitrage Logic:**
- If P(A) < P(B) × P(C) → Buy A, sell B+C (or vice versa)
- Exploits market inefficiency in conditional probabilities

**Implementation:**
```python
# Simple event arbitrage within Kalshi
# Market: "Will Lakers win?" vs "Lakers win AND Curry 30+"

lakers_win = kalshi_markets.get('lakers-win')
lakers_curry = kalshi_markets.get('lakers-win-curry-30')

# Verify market logic:
# P(lakers_win) should be >= P(lakers_win AND curry_30)
# If P(lakers_win) < P(lakers_win AND curry_30) → ARBITRAGE

lakers_yes = float(lakers_win.yes_ask_dollars)
curry_yes = float(lakers_curry.yes_ask_dollars)

# Inefficient market if:
if lakers_yes < curry_yes:
    # Buy Lakers win market, sell Curry 30+ market
    # Risk: Events aren't perfectly correlated
    profit = lakers_yes - curry_yes
    return profit > 0.03  # 3% threshold after fees
```

**Advantages:**
- ✅ No cross-exchange complexity
- ✅ Real-time data available
- ✅ Lower execution risk
- ✅ Faster implementation

**Risk:** Events aren't perfectly correlated; correlation risk exists

---

### Strategy 2: **Temporal Arbitrage (Same Event, Different Times)** ✅ **RECOMMENDED**

**Concept:** Exploit price changes in the same event over time.

**Example:**
- Day 1: Market opens at $0.50 (50% probability)
- Day 2: News breaks → Price jumps to $0.70 (70%)
- Day 3: Reversion → Price drops to $0.60

**Strategy:**
1. Monitor price time series
2. Identify overreactions (e.g., >10% daily change)
3. Trade reversion to mean

**Implementation:**
```python
# Track price time series for key markets
class PriceTracker:
    def __init__(self, max_history=100):
        self.prices = defaultdict(list)  # ticker -> [prices]
    
    def update(self, ticker: str, price: float):
        self.prices[ticker].append(price)
        if len(self.prices[ticker]) > self.max_history:
            self.prices[ticker].pop(0)
    
    def is_overreaction(self, ticker: str, threshold: float = 0.10) -> bool:
        prices = self.prices[ticker]
        if len(prices) < 2:
            return False
        return abs(prices[-1] - prices[-2]) / prices[-2] > threshold
    
    def is_mean_reversion_opportunity(self, ticker: str) -> bool:
        prices = self.prices[ticker]
        if len(prices) < 10:
            return False
        
        # Check if price has deviated significantly from 10-period SMA
        sma = sum(prices[-10:]) / 10
        current = prices[-1]
        deviation = abs(current - sma) / sma
        
        return deviation > 0.15  # 15% deviation from mean
```

**Advantages:**
- ✅ Works within single exchange
- ✅ No cross-exchange coordination needed
- ✅ Proven strategy in financial markets
- ✅ Can use Kalshi WebSocket for real-time data

**Risk:** Markets may not revert; trend continuation possible

---

### Strategy 3: **Cross-Exchange with Polymarket Only** ⚠️ **VETTING REQUIRED**

**Concept:** Use Polymarket's superior data pipeline + real-time WebSocket for arbitrage.

**Why Polymarket Alone First?**
1. **Data Quality:** Polymarket has comprehensive trade data
2. **WebSocket Available:** Real-time order book updates
3. **Established Pipeline:** poly_data already working
4. **API Access:** Easier to get API keys for Polymarket

**Implementation Path:**
```python
# Phase 1: Polymarket internal arbitrage
# Find price discrepancies between related Polymarket markets

# Phase 2: Polymarket WebSocket integration
# Real-time order book tracking
# Execute when spread > threshold

# Phase 3: Kalshi integration (if still desired)
# Only after Polymarket system is proven
```

**Prerequisites:**
1. Polymarket API authentication working
2. WebSocket connection stable
3. Trade execution capability verified

---

### Strategy 4: **Full Cross-Exchange** 🚫 **NOT RECOMMENDED**

**Why Not Recommended:**
- High complexity: Must coordinate two exchanges
- High risk: Execution timing critical
- High cost: Fees on both sides
- Low probability: Finding matching events is rare

**When It Could Work:**
- **Only** if both exchanges have identical market on same event
- **And** both have real-time price feeds
- **And** fees < spread
- **And** execution latency is minimal

**Current Status:**
- Kalshi: ✅ WebSocket working
- Polymarket: ❌ API auth required
- Matching events: ❌ Very rare

---

## Recommended Implementation Roadmap

### Phase 1: Within-Exchange Arbitrage (Weeks 1-2) ✅ **START HERE**

**Goals:**
- Build Kalshi internal arbitrage system
- Implement time-series analysis
- Backtest on historical data

**Deliverables:**
- [ ] Event arbitrage within Kalshi
- [ ] Temporal arbitrage within Kalshi  
- [ ] Monitoring dashboard
- [ ] Backtest results

**Command:**
```bash
# Test current Kalshi markets for arbitrage
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/src
/usr/local/bin/python3 -c "
from kalshi_market_fetcher import LiveMarketFetcher

kf = LiveMarketFetcher()
markets = kf.fetch_markets()

# Find markets for same event
lakers_markets = [m for m in markets if 'lakers' in (m.title or '').lower()]
warriors_markets = [m for m in markets if 'warriors' in (m.title or '').lower()]

print('Lakers markets:', len(lakers_markets))
print('Warriors markets:', len(warriors_markets))

# Look for patterns
for m in lakers_markets[:3]:
    print(f'{m.ticker}: YES={m.yes_ask_dollars}, NO={m.no_ask_dollars}')
"
```

---

### Phase 2: Polymarket WebSocket Integration (Weeks 3-4)

**Goals:**
- Get Polymarket API authentication working
- Implement real-time order book tracking
- Build trading capacity on Polymarket

**Deliverables:**
- [ ] Polymarket WebSocket connection
- [ ] Order execution capability
- [ ] Risk management controls
- [ ] Profit tracking

**Action Items:**
1. Register for Polymarket API access
2. Get API keys and private key
3. Implement Polymarket WebSocket client
4. Test with small amounts

---

### Phase 3: Cross-Exchange Arbitrage (Weeks 5-6) 🚫 **LATER**

**Goals:**
- Find matching events across both exchanges
- Execute coordinated trades
- Verify profitability after fees

**Deliverables:**
- [ ] Event matching engine
- [ ] Cross-exchange trade execution
- [ ] Profit analysis
- [ ] Risk controls

**Prerequisites:**
- Both Phase 1 and Phase 2 complete
- Profitable within-exchange strategies
- Sufficient capital for execution

---

## Immediate Next Actions

### Action 1: Test Kalshi Internal Arbitrage (Do Now)
```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/src
/usr/local/bin/python3 -c "
from kalshi_market_fetcher import LiveMarketFetcher

kf = LiveMarketFetcher()
markets = kf.fetch_markets()

# Check for related markets
event_groups = {}
for m in markets[:50]:
    title = m.title or ''
    # Group by common keywords
    if 'nba' in title.lower():
        category = 'NBA'
    elif 'nfl' in title.lower():
        category = 'NFL'
    elif 'election' in title.lower():
        category = 'Election'
    else:
        category = 'Other'
    
    if category not in event_groups:
        event_groups[category] = []
    event_groups[category].append(m)

for category, ms in event_groups.items():
    print(f'{category}: {len(ms)} markets')
    for m in ms[:2]:
        print(f'  {m.ticker}: YES={m.yes_ask_dollars}')
    print()
"
```

### Action 2: Find Polymarket Markets with Multiple Outcomes
```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/poly_data
/usr/local/bin/python3 -c "
import csv

# Look for markets with multiple outcome options
with open('markets.csv', 'r') as f:
    reader = csv.DictReader(f)
    markets = list(reader)

# Find markets with interesting structures
for m in markets[:100]:
    question = m.get('question', '')
    if 'or' in question.lower() or 'vs' in question.lower():
        print(f'{m[\"id\"]}: {question[:60]}...')
        print(f'  answer1: {m.get(\"answer1\", \"N/A\")}')
        print(f'  answer2: {m.get(\"answer2\", \"N/A\")}')
        print()
        if input(\"Continue? (y/n): \").lower() == 'n':
            break
"
```

### Action 3: Implement Within-Exchange Arbitrage Logic
```python
# Create: arbitrage_system/src/kalshi_event_arbitrage.py
# - Compare related markets on Kalshi
# - Check probability constraints
# - Identify inefficiencies

# Example:
# Market A: "Will Lakers win?" → Price X
# Market B: "Lakers win AND Curry 30+" → Price Y
# Logic: P(A) >= P(A AND B), so X >= Y
# If X < Y → Arbitrage opportunity
```

---

## Risk Management建议

### Position Sizing
- Start with **$100-500 per trade**
- Maximum **$1,000 total exposure**
- Reduce to **$50 after 3 consecutive losses**

### Stop Loss
- **Daily loss limit:** $500
- **Weekly loss limit:** $2,000
- **Pause trading** after 3 losses in a row

### Profit Taking
- **Daily profit target:** $200
- ** Weekly profit target:** $1,000
- **Take profit** when target reached

### Fees Consideration
- Kalshi: ~0.02% per trade
- Polymarket: ~0.02% per trade
- **Total:** ~0.04% per round-trip
- **Arbitrage must exceed 0.04% to profit**

---

## Conclusion

### Recommended Path:
1. **Start with Kalshi internal arbitrage** (low complexity, real data)
2. **Build Polymarket trading capability** (establish execution)
3. **Then tackle cross-exchange** (only if Phase 1 & 2 work)

### What NOT to Do:
- ❌ Don't attempt cross-exchange yet
- ❌ Don't invest capital until backtested
- ❌ Don't use live trading without stopping loss
- ❌ Don't ignore fees (they kill small spreads)

### Success Metrics:
- **Within-Exchange:** Find 5+ opportunities/week
- **Cross-Exchange:** Only after within-exchange profits consistent

---

**Ready to implement Phase 1?** I can help build the Kalshi internal arbitrage system next.
