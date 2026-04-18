# Bubu Trading Pipeline Optimizer

Optimize the complete end-to-end trading pipeline from market discovery to trade execution.

## Problem

The current pipeline has separate components that don't optimize together:
- Fetcher → Arbitrage Detector → Risk Manager → Executor
- Each component optimized independently
- No global optimization of the entire flow
- Latency accumulates at each step

## Your Task

Write a Python class `TradingPipeline` that orchestrates the entire workflow with integrated optimization.

## Components

```python
class TradingPipeline:
    def __init__(self, config):
        self.fetcher = MarketFetcher(config)
        self.detector = ArbitrageDetector(config)
        self.risk_manager = RiskManager(config)
        self.executor = TradeExecutor(config)
        self.cache = UnifiedCache(config)
    
    def run_cycle(self):
        """
        Execute one full trading cycle:
        1. Fetch latest market data
        2. Detect arbitrage opportunities
        3. Filter by risk constraints
        4. Execute trades
        5. Update performance metrics
        6. Learn from results
        """
        pass
```

## Optimization Goals

1. **Maximize end-to-end profit** - not just per-component
2. **Minimize latency** - from fetch to execution
3. **Minimize risk** - drawdown, correlation, exposure
4. **Adapt to market conditions** - dynamic strategies
5. **Learn from execution results** - feedback loop

## Current Pipeline Issues

```python
# Current - disjointed
markets = fetch_all()  # 3 seconds
opps = find_arbitrage(markets)  # 1 second
filtered = apply_risk_rules(opps)  # 0.5 seconds
for opp in filtered:
    execute_trade(opp)  # 1 second each
    # No feedback! Nothing learned.
```

## Integrated Pipeline Should

1. **Unified caching**:
   - Share cache across all components
   - Cache derived features (similarity scores, etc.)
   - Invalidate cache intelligently

2. **Streaming processing**:
   - Process markets as they arrive
   - Don't wait for full fetch
   - Early exit on high-value opportunities

3. **Adaptive thresholds**:
   - Lower thresholds when lots of capital
   - Higher thresholds in volatile markets
   - Learn from execution results

4. **Risk-aware execution**:
   - Batch orders to reduce fees
   - Prioritize by expected profit/risk ratio
   - Correlation-aware position sizing

5. **Feedback loop**:
   - Track actual execution prices vs expected
   - Adjust profit estimates based on slippage
   - Update strategy based on win/loss record

6. **Failure recovery**:
   - If Polymarket down, focus on Kalshi opportunities
   - If executor fails, log and retry
   - Circuit breakers for repeated failures

## Pipeline Steps Detail

### Step 1: Fetch (Target: <3 seconds)
```python
async def fetch_streaming(self):
    for market in fetch_kalshi_streaming():
        cache.add(market)
        if is_high_value(market):
            priority_queue.add(market)
    for market in fetch_polymarket_streaming():
        cache.add(market)
        if is_high_value(market):
            priority_queue.add(market)
```

### Step 2: Detect (Target: <1 second)
```python
def detect_arbitrage_streaming(self, market):
    # Incremental matching
    matches = cache.find_similar(market)
    for match in matches:
        if calculate_spread(market, match) > threshold:
            yield Opportunity(market, match)
```

### Step 3: Risk Filter (Target: <0.5 seconds)
```python
def risk_filter(self, opportunities):
    # Portfolio-level considerations
    current_exposure = self.get_portfolio_exposure()
    for opp in opportunities:
        if current_exposure + opp.size > max_exposure:
            continue
        if is_correlated(opp, current_positions):
            opp.reduce_size()
        yield opp
```

### Step 4: Execute (Target: <2 seconds)
```python
async def execute_batch(self, opportunities):
    # Group by exchange
    kalshi_orders = [o for o in opportunities if o.primary == "kalshi"]
    pm_orders = [o for o in opportunities if o.primary == "polymarket"]
    
    # Execute in parallel
    results = await asyncio.gather(
        execute_kalshi_batch(kalshi_orders),
        execute_polymarket_batch(pm_orders)
    )
    return results
```

### Step 5: Learn (Background)
```python
def update_models(self, execution_results):
    for result in execution_results:
        expected = result.expected_profit
        actual = result.actual_profit
        
        # Update profit model
        self.profit_model.update(result.opp_features, actual)
        
        # Update slippage model
        self.slippage_model.update(result.market_features, actual - expected)
        
        # Adjust thresholds
        if actual < 0:  # Lost money
            self.threshold_adjuster.increase_threshold(result.pattern)
```

## Configuration Space

You can tune:
- `fetch_interval_seconds`: 30-300
- `batch_size`: 1-20 orders
- `risk_threshold`: 0.01-0.2 (max portfolio risk)
- `min_profit_threshold`: 0.01-0.1
- `max_positions`: 1-20
- `correlation_limit`: 0.3-0.9
- `slippage_estimate`: 0.001-0.05

## Constraints

- Max cycle time: 10 seconds
- Max open positions: 20
- Max daily trades: 100 (avoid pattern day trader)
- Max drawdown: 10% of capital
- Must work even if one exchange is down

## Scoring

```
Score = (total_profit / max_possible_profit × 0.4) +
        (1 - latency_penalty × 0.2) +
        (1 - drawdown_penalty × 0.2) +
        (win_rate × 0.1) +
        (uptime_factor × 0.1)

Where:
- latency_penalty = max(0, (actual_time - 10s) / 10s)
- drawdown_penalty = actual_drawdown / 10%
- uptime_factor = uptime_hours / 24
```

## Integration Points

The pipeline integrates:
1. **arb_optimizer** - Best detection algorithm
2. **fetch_optimizer** - Fastest fetching strategy
3. Custom risk management
4. Exchange execution APIs
5. Performance tracking

## Key Insight

The whole is greater than the sum of parts. A pipeline that optimizes end-to-end will:
- Be faster than optimizing each component separately
- Discover interactions components alone can't see
- Adapt to real-world conditions dynamically
