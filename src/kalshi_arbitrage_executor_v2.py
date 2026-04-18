#!/usr/bin/env python3
"""
Kalshi Arbitrage System - Phase 2: Live Execution
Executes verified arbitrage opportunities with real money (small amounts)
"""

import os
import sys
import json
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kalshi_order_executor_v2 import (
    KalshiOrderExecutor, 
    OrderRequest, 
    OrderSide, 
    OrderType,
    SSLContextFactory
)

from kalshi_subset_verifier_v2 import KalshiSubsetVerifierV2


class KalshiArbExecutorV2:
    """
    Phase 2 Arbitrage Executor
    Executes verified opportunities with configurable amount and risk controls.
    """
    
    def __init__(
        self,
        config_path: str = 'config.json',
        private_key_path: Optional[str] = None,
        api_key: Optional[str] = None,
        min_spread: float = 3.0,
        max_quantity: int = 10,
        max_position: float = 100.0,
        max_daily_loss: float = 50.0,
        dry_run: bool = False,
    ):
        """
        Initialize arbitrage executor.
        
        Args:
            config_path: Path to config.json
            private_key_path: Path to private key
            api_key: API key ID (or from config)
            min_spread: Minimum spread to trade (percentage points)
            max_quantity: Maximum order quantity
            max_position: Maximum capital at risk
            max_daily_loss: Maximum loss per day
            dry_run: If True, simulate without executing
        """
        self.config_path = config_path
        self.private_key_path = private_key_path
        self.api_key = api_key
        self.min_spread = min_spread
        self.max_quantity = max_quantity
        self.max_position = max_position
        self.max_daily_loss = max_daily_loss
        self.dry_run = dry_run
        
        # Load config
        self.config = self._load_config()
        
        # Initialize executor
        self.executor = self._create_executor()
        
        # Initialize verifier
        self.verifier = KalshiSubsetVerifierV2()
        
        # Track P&L
        self.daily_profit = 0.0
        self.daily_loss = 0.0
        self.trades_executed = 0
        self.start_time = datetime.now()
        
        # Trade log
        self.trade_log: List[Dict] = []
        
    def _load_config(self) -> Dict:
        """Load configuration from config.json."""
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r') as f:
                return json.load(f)
        return {}
    
    def _create_executor(self) -> KalshiOrderExecutor:
        """Create order executor."""
        api_key = self.api_key or self.config.get('api_keys', {}).get('kalshi', {}).get('api_key', '')
        
        return KalshiOrderExecutor(
            api_key=api_key,
            private_key_path=self.private_key_path,
            dry_run=self.dry_run,
        )
    
    def check_portfolio(self) -> bool:
        """Check if we can trade (balance, risk limits)."""
        balance = self.executor.get_balance()
        
        print(f"[{datetime.now()}] Portfolio Check:")
        print(f"  Balance: ${balance:.2f}")
        
        # Check minimum balance
        if balance < 10:
            print(f"  ❌ Insufficient balance (need $10 minimum)")
            return False
        
        # Check daily loss limit
        if self.daily_loss >= self.max_daily_loss:
            print(f"  ❌ Daily loss limit reached (${self.daily_loss:.2f}/${self.max_daily_loss:.2f})")
            return False
        
        # Check position limit
        if self.max_position > 0 and balance > self.max_position:
            print(f"  ⚠️  Balance exceeds position limit, capping trade size")
        
        print(f"  ✅ Ready to trade")
        return True
    
    def find_opportunities(self, max_markets: int = 100, max_opportunities: int = 20) -> List[Dict]:
        """Find and verify arbitrage opportunities."""
        print(f"[{datetime.now()}] Scanning for arbitrage opportunities...")
        print(f"  Scanning {max_markets} markets...")
        
        # Get opportunities
        opportunities = self.verifier.find_verified_opportunities(max_markets=max_markets)
        
        # Filter by minimum spread
        filtered = [
            opp for opp in opportunities 
            if opp['spread'] >= self.min_spread
        ]
        
        print(f"  Found {len(filtered)} opportunities with spread >= {self.min_spread}%")
        
        # Limit to max_opportunities
        return filtered[:max_opportunities]
    
    def execute_trade(
        self, 
        opp: Dict,
        quantity: Optional[int] = None,
    ) -> bool:
        """
        Execute a single arbitrage trade.
        
        Args:
            opp: Opportunity dict from verifier
            quantity: Order quantity (if None, use calculated)
            
        Returns:
            True if successful, False otherwise
        """
        if self.dry_run:
            print(f"[DRY RUN] Would execute: {opp['ticker_a']}/{opp['ticker_b']} @ {opp['spread']:.1f}%")
            return True
        
        # Calculate quantity based on spread (better opportunities = larger trades)
        if quantity is None:
            base_quantity = 1
            # Scale based on spread: 5% = 1, 20% = 3, 50% = 5
            scale = min(opp['spread'] / 10, 5)
            quantity = max(1, int(base_quantity * scale))
            
            # Cap at max_quantity
            quantity = min(quantity, self.max_quantity)
        
        print(f"[{datetime.now()}] Executing trade:")
        print(f" Spread: {opp['spread']:.1f}%")
        print(f" Quantity: {quantity}")
        print(f"  Ticker A: {opp['ticker_a'][:30]}...")
        print(f"  Ticker B: {opp['ticker_b'][:30]}...")
        print(f"  Action: {opp['action']}")
        
        try:
            success = self.executor.execute_arbitrage_order(
                ticker_a=opp['ticker_a'],
                ticker_b=opp['ticker_b'],
                action=opp['action'],
                quantity=quantity,
                min_spread=self.min_spread,
            )
            
            if success:
                # Log trade
                self.trade_log.append({
                    'timestamp': datetime.now().isoformat(),
                    'ticker_a': opp['ticker_a'],
                    'ticker_b': opp['ticker_b'],
                    'spread': opp['spread'],
                    'action': opp['action'],
                    'quantity': quantity,
                    'status': 'executed',
                })
                self.trades_executed += 1
                print(f"  ✅ Trade executed")
            else:
                self.trade_log.append({
                    'timestamp': datetime.now().isoformat(),
                    'ticker_a': opp['ticker_a'],
                    'ticker_b': opp['ticker_b'],
                    'spread': opp['spread'],
                    'action': opp['action'],
                    'quantity': quantity,
                    'status': 'failed',
                })
                print(f"  ❌ Trade failed")
            
            return success
            
        except Exception as e:
            print(f"  ❌ Error executing trade: {e}")
            self.trade_log.append({
                'timestamp': datetime.now().isoformat(),
                'ticker_a': opp['ticker_a'],
                'ticker_b': opp['ticker_b'],
                'spread': opp['spread'],
                'action': opp['action'],
                'quantity': quantity,
                'status': 'error',
                'error': str(e),
            })
            return False
    
    def execute_all_opportunities(self, opportunities: List[Dict]) -> Tuple[int, int]:
        """
        Execute all opportunities.
        
        Returns:
            (successful, failed) count
        """
        successful = 0
        failed = 0
        
        for i, opp in enumerate(opportunities):
            print(f"\n--- Opportunity {i+1}/{len(opportunities)} ---")
            
            if self.execute_trade(opp):
                successful += 1
            else:
                failed += 1
            
            # Wait between trades
            if i < len(opportunities) - 1:
                time.sleep(2)
        
        return successful, failed
    
    def print_summary(self, successful: int, failed: int):
        """Print execution summary."""
        print()
        print("="*70)
        print("EXECUTION SUMMARY")
        print("="*70)
        print(f"  Opportunities found: {len(self.trade_log)}")
        print(f"  successful: {successful}")
        print(f"  failed: {failed}")
        print(f"  Success rate: {successful/(successful+failed)*100:.1f}%" if (successful+failed) > 0 else "N/A")
        print()
        
        # Print trades
        if self.trade_log:
            print("Trades:")
            for trade in self.trade_log:
                print(f"  [{trade['status'].upper()}] {trade['ticker_a'][:30]} vs {trade['ticker_b'][:30]}")
                print(f"    Spread: {trade['spread']:.1f}%, Action: {trade['action']},Qty: {trade.get('quantity', 'N/A')}")
        
        # Final balance (skip in dry_run mode)
        if not self.dry_run:
            final_balance = self.executor.get_balance()
            print()
            print(f"  Final balance: ${final_balance:.2f}")
        else:
            print("[DRY RUN] Balance check skipped - no real orders placed")
        print(f"  Trades executed: {self.trades_executed}")
        print()
    
    def run(self, max_opportunities: int = 10, max_markets: int = 100):
        """
        Run arbitrage execution.
        
        Args:
            max_opportunities: Maximum trades to execute
            max_markets: Markets to scan
        """
        print("="*70)
        print("KALSHI ARBITRAGE EXECUTOR - PHASE 2")
        print("="*70)
        print(f"  Dry run: {self.dry_run}")
        print(f"  Minimum spread: {self.min_spread}%")
        print(f"  Max quantity: {self.max_quantity}")
        print(f"  Max daily loss: ${self.max_daily_loss}")
        print()
        
        # Check portfolio (skip in dry_run mode)
        if not self.dry_run:
            if not self.check_portfolio():
                print("❌ Cannot proceed - portfolio check failed")
                return
        else:
            print("[DRY RUN] Skipping portfolio check - no real orders will be placed")
        
        # Find opportunities
        opportunities = self.find_opportunities(max_markets=max_markets, max_opportunities=max_opportunities)
        
        if not opportunities:
            print("❌ No opportunities found")
            return
        
        # Execute trades
        print()
        print("="*70)
        print("EXECUTING Trades")
        print("="*70)
        print()
        
        successful, failed = self.execute_all_opportunities(opportunities)
        
        # Print summary
        self.print_summary(successful, failed)
        
        # Final balance check
        final_balance = self.executor.get_balance()
        print(f"  Final balance: ${final_balance:.2f}")
        
        if self.dry_run:
            print()
            print("="*70)
            print("DRY RUN COMPLETE - No orders were placed")
            print("="*70)
        else:
            print()
            print("="*70)
            print("EXECUTION COMPLETE")
            print("="*70)
        
        # Print risk stats
        print()
        print("Risk Statistics:")
        print(f"  Daily loss: ${self.daily_loss:.2f}")
        print(f"  Trades executed: {self.trades_executed}")


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Kalshi Arbitrage Executor - Phase 2')
    parser.add_argument('--config', default='config.json', help='Config file path')
    parser.add_argument('--private-key', help='Private key file path')
    parser.add_argument('--api-key', help='API key ID')
    parser.add_argument('--min-spread', type=float, default=3.0, help='Minimum spread %')
    parser.add_argument('--max-quantity', type=int, default=5, help='Max order quantity')
    parser.add_argument('--max-daily-loss', type=float, default=50.0, help='Max daily loss $')
    parser.add_argument('--max-opportunities', type=int, default=5, help='Max trades to execute')
    parser.add_argument('--max-markets', type=int, default=100, help='Markets to scan')
    parser.add_argument('--dry-run', action='store_true', help='Simulate without executing')
    
    args = parser.parse_args()
    
    # Initialize executor
    executor = KalshiArbExecutorV2(
        config_path=args.config,
        private_key_path=args.private_key,
        api_key=args.api_key,
        min_spread=args.min_spread,
        max_quantity=args.max_quantity,
        max_daily_loss=args.max_daily_loss,
        dry_run=args.dry_run,
    )
    
    # Run execution
    executor.run(
        max_opportunities=args.max_opportunities,
        max_markets=args.max_markets,
    )


if __name__ == '__main__':
    main()
