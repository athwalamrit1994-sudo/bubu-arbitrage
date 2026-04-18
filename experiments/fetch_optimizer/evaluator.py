#!/usr/bin/env python3
"""
Evaluator for fetch optimizer.
Tests the candidate function on simulated API scenarios.
"""

import json
import sys
import importlib.util
from pathlib import Path
import time


def load_test_data():
    """Simulated fetch scenarios."""
    return {
        "kalshi_config": {
            "api_key": "test_key",
            "api_secret": "test_secret",
            "base_url": "https://api.elections.kalshi.com/trade-api/v2",
            "timeout": 30,
            "rate_limit": 10.0  # requests per second
        },
        "polymarket_config": {
            "api_key": "test_key",
            "api_secret": "test_secret",
            "relayer_key": "test_relayer",
            "base_url": "https://gamma-api.polymarket.com",
            "timeout": 30,
            "rate_limit": 5.0
        },
        "strategy_config": {},
        "expected_markets": {
            "kalshi": 100,  # Expected to fetch
            "polymarket": 50  # Expected to fetch (may use fallbacks)
        }
    }


def evaluate(candidate_path: str) -> dict:
    """Evaluate candidate fetcher function."""
    
    spec = importlib.util.spec_from_file_location("candidate", candidate_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fetch_all_markets = mod.fetch_all_markets
    
    data = load_test_data()
    
    # Run candidate (with timeout protection)
    start = time.time()
    try:
        result = fetch_all_markets(
            data["kalshi_config"],
            data["polymarket_config"],
            data["strategy_config"]
        )
    except Exception as e:
        return {
            "score": 0.0,
            "error": str(e),
            "fetch_time_ms": 0,
            "success_rate": 0.0
        }
    elapsed = time.time() - start
    
    # Calculate metrics
    kalshi_fetched = len(result.get("kalshi_markets", []))
    pm_fetched = len(result.get("polymarket_markets", []))
    
    expected_kalshi = data["expected_markets"]["kalshi"]
    expected_pm = data["expected_markets"]["polymarket"]
    
    # Success rates (capped at 100%)
    kalshi_rate = min(kalshi_fetched / expected_kalshi, 1.0) if expected_kalshi > 0 else 0
    pm_rate = min(pm_fetched / expected_pm, 1.0) if expected_pm > 0 else 0
    
    # Speed factor (target: 5 seconds)
    fetch_time = result.get("fetch_time_ms", elapsed * 1000)
    speed_factor = min(1.0, 5000 / fetch_time) if fetch_time > 0 else 0
    
    # Coverage factor (did we get high-value markets?)
    # Assume we got high-value if success_rate is good
    coverage_factor = (kalshi_rate + pm_rate) / 2
    
    # Error penalty
    api_calls = result.get("api_calls", 0)
    errors = len(result.get("errors", []))
    error_penalty = errors / (api_calls + 1)  # +1 to avoid division by zero
    
    # Cache efficiency (bonus for cache hits)
    cache_hits = result.get("cache_hits", 0)
    cache_bonus = min(0.1, cache_hits / 100)  # Max 0.1 bonus
    
    # Speed penalty if too slow
    speed_penalty = 0
    if fetch_time > 10000:  # > 10 seconds
        speed_penalty = (fetch_time - 10000) / 10000 * 0.5
    
    # Overall score
    score = (
        coverage_factor * 0.4 +
        speed_factor * 0.3 +
        cache_bonus -
        error_penalty * 0.2 -
        speed_penalty
    )
    
    score = max(0.0, min(1.0, score))  # Clamp to 0-1
    
    return {
        "score": round(score, 3),
        "kalshi_fetched": kalshi_fetched,
        "polymarket_fetched": pm_fetched,
        "kalshi_rate": round(kalshi_rate, 3),
        "pm_rate": round(pm_rate, 3),
        "fetch_time_ms": fetch_time,
        "speed_factor": round(speed_factor, 3),
        "cache_hits": cache_hits,
        "api_calls": api_calls,
        "errors": errors
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python evaluator.py <path_to_candidate>")
        sys.exit(1)
    
    result = evaluate(sys.argv[1])
    print(json.dumps(result))
