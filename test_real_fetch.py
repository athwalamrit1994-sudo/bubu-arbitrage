#!/usr/bin/env python3
"""
Test real market data fetchers
SAFELY tests if API credentials work
No trades, just data fetching
"""

import json
import logging
from pathlib import Path
import sys

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_real_data_fetch():
    """Test fetching real market data."""
    print("=" * 70)
    print("TESTING REAL MARKET DATA FETCH")
    print("=" * 70)
    print()
    
    # Load config
    sys.path.insert(0, "src")
    from real_market_fetchers import KalshiRealFetcher, PolymarketRealFetcher
    
    with open("config.json") as f:
        config = json.load(f)
    
    # Test Kalshi
    print("1. Testing Kalshi API...")
    print("-" * 70)
    try:
        kalshi = KalshiRealFetcher(config["api_keys"]["kalshi"])
        k_markets = kalshi.fetch_markets()
        print(f"✅ SUCCESS: Found {len(k_markets)} Kalshi markets")
        for m in k_markets[:3]:
            print(f"   {m['ticker']}: {m['title'][:60]}")
            print(f"      YES ask: ${m.get('yes_ask_dollars'):.2f}")
        print()
    except Exception as e:
        print(f"❌ FAILED: {e}")
        print()
    
    # Test Polymarket
    print("2. Testing Polymarket API...")
    print("-" * 70)
    try:
        pm = PolymarketRealFetcher(config["api_keys"]["polymarket"])
        pm_markets = pm.fetch_markets()
        print(f"✅ SUCCESS: Found {len(pm_markets)} Polymarket markets")
        for m in pm_markets[:3]:
            print(f"   {m['id']}: {m['question'][:60]}")
            if m.get('outcomes'):
                yes_price = next((o['price'] for o in m['outcomes'] if o['name'].lower() == 'yes'), None)
                if yes_price:
                    print(f"      YES price: ${yes_price:.2f}")
        print()
    except Exception as e:
        print(f"❌ FAILED: {e}")
        print()
    
    print("=" * 70)
    print("TEST COMPLETE")
    print("=" * 70)
    print()
    print("If both APIs succeeded, you can run:")
    print("  python3 production_trader.py --max-cycles 1")
    print()

if __name__ == "__main__":
    test_real_data_fetch()
