#!/usr/bin/env python3
"""
Evaluator for pipeline optimizer.
Tests the complete trading pipeline.
"""

import json
import sys
import importlib.util
import asyncio


def evaluate(candidate_path: str) -> dict:
    """Evaluate candidate trading pipeline."""
    
    spec = importlib.util.spec_from_file_location("candidate", candidate_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    
    TradingPipeline = mod.TradingPipeline
    
    # Create pipeline with test config
    config = {
        "fetcher": {
            "base_url_kalshi": "https://api.elections.kalshi.com",
            "base_url_polymarket": "https://gamma-api.polymarket.com",
            "timeout": 5
        },
        "detector": {
            "min_spread": 0.03,
            "min_similarity": 0.5
        },
        "risk": {
            "max_positions": 5,
            "max_exposure": 0.5
        },
        "executor": {
            "dry_run": True
        },
        "cache": {
            "ttl_seconds": 60
        }
    }
    
    # Create pipeline
    pipeline = TradingPipeline(config)
    
    # Run multiple cycles
    results = []
    total_latency = 0
    
    for i in range(3):  # Run 3 cycles
        try:
            # Use asyncio to run async method
            result = asyncio.run(pipeline.run_cycle())
            results.append(result)
            total_latency += result.get("latency_ms", 0)
        except Exception as e:
            return {
                "score": 0.0,
                "error": str(e),
                "cycles_completed": i
            }
    
    # Calculate metrics
    avg_latency = total_latency / len(results) if results else 0
    avg_trades = sum(r.get("trades_executed", 0) for r in results) / len(results)
    
    # Scoring
    # Target latency: 10 seconds
    latency_factor = min(1.0, 10000 / avg_latency) if avg_latency > 0 else 0
    
    # Profit potential (simulated)
    profit_per_cycle = avg_trades * 0.05  # Assume 5% profit per trade
    
    # Uptime/scalability
    cycles_completed = len(results)
    
    # Overall score
    score = (
        latency_factor * 0.3 +
        min(profit_per_cycle * 5, 0.5) +  # Cap profit score
        (cycles_completed / 3) * 0.2  # Full points if all cycles complete
    )
    
    return {
        "score": round(score, 3),
        "avg_latency_ms": round(avg_latency, 1),
        "latency_factor": round(latency_factor, 3),
        "avg_trades_per_cycle": round(avg_trades, 2),
        "cycles_completed": cycles_completed,
        "profit_estimate_per_cycle": round(profit_per_cycle, 3)
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python evaluator.py <path_to_candidate>")
        sys.exit(1)
    
    result = evaluate(sys.argv[1])
    print(json.dumps(result))
