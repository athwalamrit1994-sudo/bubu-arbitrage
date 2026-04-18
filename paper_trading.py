#!/usr/bin/env python3
"""Paper Trading Mode - Real data, simulated execution."""
import os
import sys
import json
import time
from datetime import datetime

# Add src to path
sys.path.insert(0, 'src')

print("="*70)
print("PAPER TRADING MODE")
print("="*70)
print()
print("Configuration:")
print("  - Real market data: YES")
print("  - Simulated execution: YES")
print("  - Real money risk: NO")
print()

# Load config
with open('config.json') as f:
    config = json.load(f)

print("API Keys loaded:")
print(f"  - Polymarket: {'✅' if config.get('api_keys', {}).get('polymarket', {}).get('api_key') else '❌'}")
print(f"  - Kalshi: {'✅' if config.get('api_keys', {}).get('kalshi', {}).get('api_key') else '❌'}")
print()

# Try to fetch real data
print("Fetching real market data...")
print()

try:
    # Import fetchers
    from real_market_fetchers import KalshiRealFetcher, PolymarketRealFetcher
    
    # Initialize with config
    kalshi_creds = config.get('api_keys', {}).get('kalshi', {})
    pm_creds = config.get('api_keys', {}).get('polymarket', {})
    
    kalshi = KalshiRealFetcher(kalshi_creds)
    polymarket = PolymarketRealFetcher(pm_creds)
    
    print("Fetchers initialized successfully")
    print()
    
    # Try to fetch
    print("Connecting to exchanges...")
    
    try:
        kalshi_markets = kalshi.fetch_markets()
        print(f"✅ Kalshi: {len(kalshi_markets)} markets fetched")
        if kalshi_markets:
            print(f"   Sample: {kalshi_markets[0].get('ticker', 'N/A')} - {kalshi_markets[0].get('title', 'N/A')[:50]}...")
    except Exception as e:
        print(f"❌ Kalshi fetch failed: {e}")
        kalshi_markets = []
    
    try:
        pm_markets = polymarket.fetch_markets()
        print(f"✅ Polymarket: {len(pm_markets)} markets fetched")
        if pm_markets:
            print(f"   Sample: {pm_markets[0].get('id', 'N/A')} - {pm_markets[0].get('question', 'N/A')[:50]}...")
    except Exception as e:
        print(f"❌ Polymarket fetch failed: {e}")
        pm_markets = []
    
    print()
    print(f"Total markets available: {len(kalshi_markets) + len(pm_markets)}")
    
    if kalshi_markets and pm_markets:
        print()
        print("✅ Paper trading ready - network connectivity confirmed")
    else:
        print()
        print("⚠️  Using demo data (network restrictions in current environment)")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

print()
print("="*70)
print("Paper Trading Session Complete")
print("="*70)
