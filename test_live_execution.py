#!/usr/bin/env python3
"""
Kalshi Arbitrage Executor - Live Test
Test live execution with small amounts.
"""

import os
import sys

# Add script directory to path
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, script_dir)

# Add src directory to path
src_dir = os.path.join(script_dir, 'src')
sys.path.insert(0, src_dir)

import json
from datetime import datetime

from kalshi_arbitrage_executor_v2 import KalshiArbExecutorV2


def main():
    print("="*70)
    print("KALSHI ARBITRAGE EXECUTOR - LIVE TEST")
    print("="*70)
    print()
    
    # Load config
    config_path = os.path.join(script_dir, 'config.json')
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        api_key = config.get('api_keys', {}).get('kalshi', {}).get('api_key', '')
        print(f"API Key from config: {api_key[:20]}...")
    else:
        print(f"Config file not found: {config_path}")
        print("Please create config.json with your API key")
        return
    
    # Get private key path
    private_key_path = os.path.join(script_dir, 'kalshi_private_key.pem')
    
    # Create executor with dry_run=True for safe testing
    print()
    print("Initializing executor...")
    print(f"  Config: {config_path}")
    print(f"  Private Key: {private_key_path}")
    print(f"  Dry Run: TRUE (safe test mode)")
    print()
    
    executor = KalshiArbExecutorV2(
        config_path=config_path,
        private_key_path=private_key_path,
        api_key=api_key,
        min_spread=3.0,
        max_quantity=1,  # Small test quantity
        max_daily_loss=10.0,  # Small daily limit
        dry_run=True,  # Safe test mode
    )
    
    # Run test
    print("="*70)
    print("TEST RUN - NO REAL ORDERS WILL BE PLACED")
    print("="*70)
    print()
    
    executor.run(
        max_opportunities=3,  # Test with 3 opportunities
        max_markets=20,  # Scan 20 markets
    )
    
    print()
    print("="*70)
    print("TEST COMPLETE")
    print("="*70)
    print()
    print("To run actual trades:")
    print("  1. Verify your private key file is correct")
    print("  2. Remove --dry-run flag or set dry_run=False")
    print("  3. Start with small amounts ($10-50)")
    print("  4. Monitor your Kalshi dashboard for order execution")
    print()
    print("Example:")
    print("  python3 test_live_execution.py --max-quantity 1 --max-daily-loss 10")


if __name__ == '__main__':
    main()
