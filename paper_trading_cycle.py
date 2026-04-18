#!/usr/bin/env python3
"""
Single paper trading cycle - called by the 24h runner.
"""

import sys
import json
import urllib.request
import ssl
from pathlib import Path
from datetime import datetime

# Add paths
sys.path.insert(0, str(Path(__file__).parent / "src"))
sys.path.insert(0, str(Path(__file__).parent / "experiments" / "arb_optimizer" / "best"))

from real_market_fetchers import KalshiRealFetcher, PolymarketRealFetcher
from best_step_001 import find_arbitrage

def main():
    # Load config
    with open("config.json") as f:
        config = json.load(f)
    
    # Fetch markets
    kalshi = KalshiRealFetcher(config["api_keys"]["kalshi"])
    k_markets = kalshi.fetch_markets()
    
    pm = PolymarketRealFetcher(config["api_keys"]["polymarket"])
    pm_markets = pm.fetch_markets()
    
    # Find arbitrage
    arb_config = {
        "min_spread": 0.02,
        "min_similarity": 0.4,
        "max_opportunities": 10
    }
    
    opportunities = find_arbitrage(k_markets, pm_markets, arb_config)
    
    # Log results (will be captured by trading.log via production_trader.py)
    print(f"[{datetime.now().isoformat()}] Cycle complete: {len(opportunities)} opportunities")
    
    return len(opportunities)

if __name__ == "__main__":
    main()
