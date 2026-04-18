#!/usr/bin/env python3
"""
Kalshi Order Executor - Test Script
Test order execution with small amounts before live trading.
"""

import os
import sys
import json
import time
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kalshi_order_executor import KalshiOrderExecutor, OrderRequest, OrderSide, OrderType
from kalshi_subset_verifier_v2 import KalshiSubsetVerifierV2


def load_config():
    """Load configuration from config.json."""
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config.json')
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            return json.load(f)
    return {}


def load_private_key():
    """Load private key from file."""
    # Try common locations
    key_paths = [
        '/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/kalshi_private_key.pem',
        '/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/private_key.pem',
        '/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/private.key',
    ]
    
    for path in key_paths:
        if os.path.exists(path):
            with open(path, 'r') as f:
                return f.read()
    
    return None


def place_test_orders(executor, ticker_a: str, ticker_b: str, quantity: int = 1):
    """
    Place small test orders to verify execution.
    
    Returns True if successful, False otherwise.
    """
    print(f"[{datetime.now()}] Placing test orders...")
    print(f"  Quantity: {quantity}")
    print()
    
    # Get balance
    balance = executor.get_balance()
    if balance < quantity:
        print(f"Error: Insufficient balance: ${balance} < ${quantity}")
        return False
    
    # Create orders
    order_a = OrderRequest(
        ticker=ticker_a,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=quantity,
    )
    
    order_b = OrderRequest(
        ticker=ticker_b,
        side=OrderSide.SELL,
        order_type=OrderType.MARKET,
        quantity=quantity,
    )
    
    # Execute batch orders
    try:
        orders_result = executor.place_batch_orders([order_a, order_b])
        
        if orders_result:
            print(f"[SUCCESS] Placed {len(orders_result)} orders:")
            for order in orders_result:
                print(f"  Order ID: {order.order_id}")
                print(f"  Ticker: {order.ticker}")
                print(f"  Side: {order.side}")
                print(f"  Status: {order.status}")
                print(f"  Quantity: {order.quantity}")
                print()
            
            return True
        else:
            print("[FAILED] No orders were placed")
            return False
            
    except Exception as e:
        print(f"[ERROR] Failed to place orders: {e}")
        return False


def run_arbitrage_test(executor: KalshiOrderExecutor, verifier: KalshiSubsetVerifierV2, max_trades: int = 3):
    """
    Run test arbitrage orders on verified opportunities.
    
    Args:
        executor: KalshiOrderExecutor instance
        verifier: KalshiSubsetVerifierV2 instance
        max_trades: Maximum number of trades to execute
    """
    print("="*70)
    print("KALSHI ARBITRAGE TEST")
    print("="*70)
    print()
    
    # Test 1: Check portfolio balance
    print("Test 1: Checking portfolio balance...")
    balance = executor.get_balance()
    print(f"  Balance: ${balance:.2f}")
    print()
    
    if balance < 10:
        print("Warning: Low balance. Please fund your account.")
        print("For testing, you may need to contact Kalshi support to fund a test account.")
        return
    
    # Test 2: Find verified opportunities
    print("Test 2: Finding verified arbitrage opportunities...")
    opportunities = verifier.find_verified_opportunities(max_markets=100)
    
    if not opportunities:
        print("  No verified opportunities found. Retrying...")
        time.sleep(5)
        opportunities = verifier.find_verified_opportunities(max_markets=100)
    
    print(f"  Found {len(opportunities)} opportunities")
    print()
    
    # Test 3: Execute trades
    print("Test 3: Executing arbitrage trades...")
    
    executed_count = 0
    successful_count = 0
    
    for opp in opportunities:
        if executed_count >= max_trades:
            break
        
        spread = opp['spread']
        
        # Skip if spread too low
        if spread < 5:
            print(f"  Skipping small spread: {spread:.1f}%")
            continue
        
        # Execute arbitrage
        ticker_a = opp['ticker_a']
        ticker_b = opp['ticker_b']
        action = opp['action']
        
        print(f"[{datetime.now()}] Attempting arbitrage:")
        print(f"  Ticker A: {ticker_a[:30]}...")
        print(f"  Ticker B: {ticker_b[:30]}...")
        print(f"  Spread: {spread:.1f}%")
        print(f"  Action: {action}")
        print()
        
        success = place_test_orders(executor, ticker_a, ticker_b, quantity=1)
        
        if success:
            successful_count += 1
            executed_count += 1
        
        # Wait between orders
        time.sleep(1)
    
    # Test 4: Verify executed orders
    print("Test 4: Verifying executed orders...")
    orders = executor.get_orders()
    print(f"  Total orders: {len(orders)}")
    
    for order in orders[:5]:
        print(f"  Order ID: {order.order_id}")
        print(f"  Ticker: {order.ticker}")
        print(f"  Status: {order.status}")
        print()
    
    # Summary
    print("="*70)
    print("TEST SUMMARY")
    print("="*70)
    print(f"  Opportunities scanned: {len(opportunities)}")
    print(f"  Trades attempted: {executed_count}")
    print(f"  Trades successful: {successful_count}")
    print(f"  Success rate: {successful_count/executed_count*100:.1f}%" if executed_count > 0 else "N/A")
    print()
    
    final_balance = executor.get_balance()
    print(f"  Final balance: ${final_balance:.2f}")
    
    if final_balance > balance:
        print(f"  Profit: ${final_balance - balance:.2f}")
    elif final_balance < balance:
        print(f"  Loss: ${balance - final_balance:.2f}")
    else:
        print("  No change (orders may be pending)")
    
    return successful_count > 0


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Kalshi Order Executor Test')
    parser.add_argument('--config', default='config.json', help='Config file path')
    parser.add_argument('--api-key', help='API key ID')
    parser.add_argument('--private-key', help='Private key file path')
    parser.add_argument('--max-trades', type=int, default=3, help='Maximum trades to execute')
    parser.add_argument('--ticker-a', help='First ticker (skip scan, use this ticker)')
    parser.add_argument('--ticker-b', help='Second ticker (skip scan, use this ticker)')
    
    args = parser.parse_args()
    
    # Load config
    config = load_config()
    
    # Get API key from args or config
    api_key = args.api_key or config.get('api_keys', {}).get('kalshi', {}).get('api_key', '')
    
    if not api_key:
        print("Error: No API key provided. Set --api-key or update config.json")
        return
    
    # Get private key from args or config
    private_key_string = None
    if args.private_key:
        with open(args.private_key, 'r') as f:
            private_key_string = f.read()
    else:
        private_key_string = load_private_key()
    
    if not private_key_string:
        print("Error: No private key provided. Set --private-key or save key file.")
        return
    
    print("="*70)
    print("KALSHI ORDER EXECUTOR TEST")
    print("="*70)
    print()
    print(f"API Key: {api_key[:20]}...")
    print(f"Private Key: {'***' if private_key_string else 'NOT FOUND'}")
    print()
    
    # Initialize executor
    try:
        executor = KalshiOrderExecutor(
            api_key=api_key,
            private_key_string=private_key_string,
        )
        print("[OK] Order executor initialized")
    except Exception as e:
        print(f"[ERROR] Failed to initialize executor: {e}")
        return
    
    # Initialize verifier
    verifier = KalshiSubsetVerifierV2()
    print("[OK] Subset verifier initialized")
    print()
    
    # Test modes
    if args.ticker_a and args.ticker_b:
        # Direct test with specified tickers
        print("Mode: Direct Order Test")
        success = place_test_orders(executor, args.ticker_a, args.ticker_b)
    else:
        # Full arbitrage test
        print("Mode: Arbitrage Test")
        success = run_arbitrage_test(executor, verifier, max_trades=args.max_trades)
    
    if success:
        print()
        print("="*70)
        print("TEST COMPLETED SUCCESSFULLY")
        print("="*70)
        print()
        print("Next steps:")
        print("1. Verify orders executed on Kalshi dashboard")
        print("2. Monitor settlements")
        print("3. Track P&L")
        print("4. If profitable, scale up to $50-100 trades")
    else:
        print()
        print("="*70)
        print("TEST COMPLETED WITH ISSUES")
        print("="*70)
        print()
        print("Possible issues:")
        print("- API key may not have trading permissions")
        print("- Private key may not match API key")
        print("- Insufficient balance")
        print("- Network error")
        print()
        print("Check logs above for details.")


if __name__ == '__main__':
    main()
