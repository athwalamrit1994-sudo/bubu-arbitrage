# Bubu Market Fetcher Optimizer

Optimize the market data fetching pipeline for Kalshi and Polymarket prediction markets.

## Problem

The current fetcher has multiple issues:
- Polymarket REST API returns 403 (Cloudflare blocked)
- No intelligent caching strategy
- Fixed retry logic wastes time on permanent failures
- No prioritization of high-value markets
- Synchronous fetching is slow

## Your Task

Write a Python function `fetch_all_markets(kalshi_config, polymarket_config, strategy_config)` that efficiently fetches all market data with minimal latency and maximum reliability.

## Inputs

```python
kalshi_config: {
    "api_key": str,
    "api_secret": str,
    "base_url": str,
    "timeout": int,
    "rate_limit": float  # requests per second
}

polymarket_config: {
    "api_key": str,
    "api_secret": str,
    "relayer_key": str,
    "base_url": str,
    "timeout": int,
    "rate_limit": float
}

strategy_config: Dict  # hyperparameters you can tune
```

## Outputs

```python
{
    "kalshi_markets": List[Dict],      # Successfully fetched
    "polymarket_markets": List[Dict], # Successfully fetched
    "fetch_time_ms": int,              # Total time
    "success_rate": float,             # 0-1
    "cache_hits": int,
    "api_calls": int,
    "errors": List[str]                # For debugging
}
```

## Optimization Goals

1. **Minimize total fetch time** - target <5 seconds for all markets
2. **Maximize success rate** - get data even when APIs are flaky
3. **Minimize API calls** - respect rate limits, use caching
4. **Prioritize high-value markets** - active, high volume first
5. **Graceful degradation** - partial data better than no data

## Current Issues

```python
# Current approach - too simple
for market in all_markets:
    try:
        data = requests.get(url)  # Fails on 403
        results.append(data)
    except:
        pass  # Silently drops data
```

## Better Approach Should Handle

1. **Multi-strategy fallback**:
   - Strategy 1: Official REST API
   - Strategy 2: Public endpoint (if available)
   - Strategy 3: CSV snapshot fallback
   - Strategy 4: WebSocket for real-time

2. **Intelligent caching**:
   - Cache active markets for 1 minute
   - Cache closed markets for 1 hour
   - Cache metadata (titles, tickers) for 1 day

3. **Parallel fetching**:
   - Fetch both exchanges concurrently
   - Batch API calls where possible
   - Use ThreadPoolExecutor

4. **Adaptive rate limiting**:
   - Start fast, slow down on 429 errors
   - Exponential backoff with jitter
   - Different limits for each exchange

5. **Selective fetching**:
   - Skip markets that closed >7 days ago
   - Prioritize markets with recent volume
   - Skip markets below min_volume threshold

## Constraints

- Must respect Kalshi rate limit (~10 req/sec)
- Must respect Polymarket limits (unknown, be conservative)
- Handle 403, 404, 429, 500 errors gracefully
- Don't hammer APIs (exponential backoff required)
- Cache must be persistent (disk or memory)

## Scoring

```
Score = (success_rate × 0.4) + 
        (speed_factor × 0.3) + 
        (coverage_factor × 0.2) - 
        (error_penalty × 0.1)

Where:
- success_rate = markets_fetched / markets_attempted
- speed_factor = min(1.0, 5000ms / actual_time_ms)
- coverage_factor = high_value_markets_fetched / total_high_value
- error_penalty = api_errors / total_calls
```

## Key Insights

1. **Kalshi is reliable** but rate-limited - cache aggressively
2. **Polymarket blocks** REST API - need multiple strategies
3. **Most markets don't change** - cache inactive ones
4. **Volume indicates importance** - prioritize high-volume
5. **Time of day matters** - more activity during market hours
