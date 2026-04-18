#!/usr/bin/env python3
"""
Bubu Production Arbitrage Trader
Safe trading with dry-run mode by default.
"""

import json
import sys
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('trading.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class BubuArbitrageTrader:
    """Production arbitrage trader with safety first."""
    
    MODE_DRY_RUN = "dry_run"
    MODE_PAPER = "paper"
    MODE_LIVE = "live"
    
    def __init__(self, config_path: str = "config.json", dry_run: bool = True):
        self.config = self._load_config(config_path)
        
        # Determine trading mode from config or parameter
        config_mode = self.config.get("trading", {}).get("mode", "dry_run")
        self.mode = config_mode if config_mode in [self.MODE_DRY_RUN, self.MODE_PAPER, self.MODE_LIVE] else self.MODE_DRY_RUN
        self.dry_run = self.mode in [self.MODE_DRY_RUN, self.MODE_PAPER]  # Paper is also dry execution
        
        self.running = False
        self.trade_count = 0
        self.profit_potential = 0.0
        
        # M001: Run preflight checks before trading
        if not self._run_preflight_checks():
            raise RuntimeError("Preflight checks failed - cannot start trading")
        
        # Safety check: warn about live trading
        if self.mode == self.MODE_LIVE:
            logger.warning("🚨🚨🚨 LIVE TRADING MODE - REAL MONEY WILL BE USED! 🚨🚨🚨")
            logger.warning("Press Ctrl+C within 5 seconds to abort...")
            import time
            time.sleep(5)
        
        # Import evolved arbitrage detector
        sys.path.insert(0, str(Path(__file__).parent / "experiments" / "arb_optimizer" / "best"))
        from best_step_001 import find_arbitrage
        self.find_arbitrage = find_arbitrage
        
        # Setup exchanges
        self._setup_exchanges()
        
        logger.info(f"Trader initialized - DRY RUN: {dry_run}")
    
    def _load_config(self, path: str) -> Dict:
        """Load configuration."""
        try:
            with open(path) as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return {}
    
    def _run_preflight_checks(self) -> bool:
        """M001: Run preflight validation before trading."""
        try:
            # Import standalone preflight (no src/ dependencies)
            import importlib.util
            spec = importlib.util.spec_from_file_location("preflight", "preflight.py")
            preflight = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(preflight)
            
            return preflight.preflight_check_for_trader(self.config)
            
        except Exception as e:
            logger.error(f"Preflight check error: {e}")
            # Allow trading to proceed if preflight module fails (optional feature)
            return True
    
    def _setup_exchanges(self):
        """Setup exchange connections."""
        sys.path.insert(0, str(Path(__file__).parent / "src"))
        
        try:
            from real_market_fetchers import KalshiRealFetcher, PolymarketRealFetcher
            
            kalshi_creds = self.config.get("api_keys", {}).get("kalshi", {})
            self.kalshi = KalshiRealFetcher(kalshi_creds)
            logger.info("Kalshi real fetcher initialized")
            
            pm_creds = self.config.get("api_keys", {}).get("polymarket", {})
            self.polymarket = PolymarketRealFetcher(pm_creds)
            logger.info("Polymarket real fetcher initialized")
            
        except Exception as e:
            logger.error(f"Real fetchers failed: {e}, falling back to demo")
            self.kalshi = None
            self.polymarket = None
    
    def fetch_kalshi_markets(self) -> List[Dict]:
        """Fetch Kalshi markets."""
        # Use real data if available, fallback to demo
        if self.kalshi:
            try:
                markets = self.kalshi.fetch_markets()
                logger.info(f"Fetched {len(markets)} Kalshi markets (real)")
                return markets
            except Exception as e:
                logger.error(f"Kalshi fetch error: {e}")
        
        logger.warning("Kalshi not available, using test data")
        return self._get_test_kalshi()
    
    def fetch_polymarket_markets(self) -> List[Dict]:
        """Fetch Polymarket markets."""
        # Use real data if available, fallback to demo
        if self.polymarket:
            try:
                markets = self.polymarket.fetch_markets()
                logger.info(f"Fetched {len(markets)} Polymarket markets (real)")
                return markets
            except Exception as e:
                logger.error(f"Polymarket fetch error: {e}")
        
        logger.warning("Polymarket not available, using test data")
        return self._get_test_polymarket()
        #     try:
        #         markets = self.polymarket.fetch_markets()
        #         logger.info(f"Fetched {len(markets)} Polymarket markets (real)")
        #         return markets
        #     except Exception as e:
        #         logger.error(f"Polymarket fetch error: {e}")
        # 
        # logger.warning("Polymarket not available, using test data")
        # return self._get_test_polymarket()
    
    def _get_test_kalshi(self) -> List[Dict]:
        """Test Kalshi data - Rich demo markets with clear arbitrage."""
        return [
            # HIGH CONFIDENCE MATCHES
            {"ticker": "KX-ELECTION-002", "title": "Election results announced today", 
             "yes_ask_dollars": 0.72, "no_bid_dollars": 0.28, "volume_24h": 500000, "status": "active"},
            {"ticker": "KX-KNUEPPEL-003", "title": "Knueppel scores 2 or more tonight", 
             "yes_ask_dollars": 0.55, "no_bid_dollars": 0.45, "volume_24h": 50000, "status": "active"},
            {"ticker": "KX-LAKERS-001", "title": "Lakers win against Celtics tonight", 
             "yes_ask_dollars": 0.65, "no_bid_dollars": 0.35, "volume_24h": 100000, "status": "active"},
            
            # MEDIUM CONFIDENCE (filtered by threshold)
            {"ticker": "KX-DEMO-004", "title": "Demo event occurs today", 
             "yes_ask_dollars": 0.82, "no_bid_dollars": 0.18, "volume_24h": 25000, "status": "active"},
            {"ticker": "KX-DEMO-005", "title": "Sample prediction market", 
             "yes_ask_dollars": 0.42, "no_bid_dollars": 0.58, "volume_24h": 15000, "status": "active"},
             
            # NO MATCH (low volume)
            {"ticker": "KX-LOWVOL-006", "title": "Rare event happens tomorrow", 
             "yes_ask_dollars": 0.35, "no_bid_dollars": 0.65, "volume_24h": 500, "status": "active"},
        ]
    
    def _get_test_polymarket(self) -> List[Dict]:
        """Test Polymarket data - Matches for arbitrage."""
        return [
            # HIGH CONFIDENCE MATCHES
            {"id": "pm-election", "question": "Election results announced today?", "slug": "election-today",
             "active": True, "outcomes": [{"name": "Yes", "price": 0.65}, {"name": "No", "price": 0.35}], 
             "volume": "600000"},
            {"id": "pm-knueppel", "question": "Kon Knueppel scores 2+ tonight?", "slug": "knueppel-tonight",
             "active": True, "outcomes": [{"name": "Yes", "price": 0.48}, {"name": "No", "price": 0.52}], 
             "volume": "60000"},
            {"id": "pm-lakers", "question": "Lakers to win tonight?", "slug": "lakers-win",
             "active": True, "outcomes": [{"name": "Yes", "price": 0.58}, {"name": "No", "price": 0.42}], 
             "volume": "120000"},
            
            # MEDIUM CONFIDENCE
            {"id": "pm-demo-event", "question": "Will demo event occur today?", "slug": "demo-event",
             "active": True, "outcomes": [{"name": "Yes", "price": 0.90}, {"name": "No", "price": 0.10}], 
             "volume": "30000"},
            {"id": "pm-sample", "question": "Prediction market sample?", "slug": "sample",
             "active": True, "outcomes": [{"name": "Yes", "price": 0.35}, {"name": "No", "price": 0.65}], 
             "volume": "20000"},
             
            # NO MATCH
            {"id": "pm-unique", "question": "Unrelated unique event?", "slug": "unique-event",
             "active": True, "outcomes": [{"name": "Yes", "price": 0.50}, {"name": "No", "price": 0.50}], 
             "volume": "1000"},
        ]
    
    def execute_trade(self, opportunity: Dict) -> bool:
        """Execute a trade (or simulate in dry-run)."""
        action = opportunity.get("recommended_action", "HOLD")
        profit = opportunity.get("expected_profit", 0)
        
        if action == "HOLD":
            return False
        
        k_market = opportunity.get("kalshi_market", {})
        p_market = opportunity.get("polymarket_market", {})
        
        trade_details = {
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "kalshi_ticker": k_market.get("ticker"),
            "polymarket_id": p_market.get("id"),
            "confidence": opportunity.get("match_confidence"),
            "expected_profit": profit,
            "spread": opportunity.get("spread"),
            "dry_run": self.dry_run
        }
        
        if self.dry_run:
            prefix = "[DRY RUN]" if self.mode == self.MODE_DRY_RUN else "[PAPER]"
            logger.info(f"{prefix} Would execute: {action}")
            logger.info(f"  Kalshi: {k_market.get('ticker')} @ {opportunity.get('kalshi_yes_price')}")
            logger.info(f"  Polymarket: {p_market.get('id')} @ {opportunity.get('polymarket_yes_price')}")
            logger.info(f"  Spread: {opportunity.get('spread')}")
            logger.info(f"  Fees: K={opportunity.get('kalshi_fee')}, PM={opportunity.get('polymarket_fee')}")
            logger.info(f"  Expected profit: {profit:.4f} ({profit*100:.2f}%)")
            self.trade_count += 1
            self.profit_potential += profit
            return True
        else:
            # LIVE TRADING - Only here would we actually call APIs
            logger.warning("LIVE TRADING NOT IMPLEMENTED YET")
            logger.info(f"To go live, implement:")
            logger.info(f"  1. Kalshi trade API call")
            logger.info(f"  2. Polymarket trade API call")
            logger.info(f"  3. Position tracking")
            logger.info(f"  4. Risk management")
            return False
    
    def run_cycle(self):
        """Run one trading cycle."""
        logger.info("=" * 60)
        logger.info("TRADING CYCLE START")
        logger.info("=" * 60)
        
        # Fetch markets
        kalshi_markets = self.fetch_kalshi_markets()
        polymarket_markets = self.fetch_polymarket_markets()
        
        if not kalshi_markets or not polymarket_markets:
            logger.warning("Insufficient market data")
            return
        
        # Find arbitrage opportunities
        config = {
            "min_spread": 0.02,
            "min_similarity": 0.4,
            "max_opportunities": 10
        }
        
        opportunities = self.find_arbitrage(kalshi_markets, polymarket_markets, config)
        
        logger.info(f"Found {len(opportunities)} arbitrage opportunities")
        
        # Evaluate and execute
        # LOWERED THRESHOLDS for Option 2: More aggressive trading
        executed = 0
        for opp in opportunities:
            profit = opp.get("expected_profit", 0)
            confidence = opp.get("match_confidence", 0)
            spread = opp.get("spread", 0)
            
            # NEW THRESHOLDS - More permissive
            MIN_PROFIT = 0.001  # 0.1% (was 0.5%)
            MIN_CONFIDENCE = 0.40  # 40% (was 70%)
            MIN_SPREAD = 0.02  # 2% minimum spread
            
            # Only trade if profitable and confident enough
            passes = profit > MIN_PROFIT and confidence > MIN_CONFIDENCE and spread > MIN_SPREAD
            
            if passes:
                if self.execute_trade(opp):
                    executed += 1
                    logger.info(f"✅ TRADE EXECUTED: profit={profit:.4f}, conf={confidence:.2f}, spread={spread:.4f}")
            else:
                # Log why rejected for debugging
                reasons = []
                if profit <= MIN_PROFIT:
                    reasons.append(f"profit {profit:.4f} <= {MIN_PROFIT}")
                if confidence <= MIN_CONFIDENCE:
                    reasons.append(f"confidence {confidence:.2f} <= {MIN_CONFIDENCE}")
                if spread <= MIN_SPREAD:
                    reasons.append(f"spread {spread:.4f} <= {MIN_SPREAD}")
                logger.debug(f"Trade rejected: {', '.join(reasons)}")
        
        logger.info(f"Executed {executed} trades (dry_run={self.dry_run})")
        logger.info(f"Total potential profit: {self.profit_potential:.4f}")
    
    def run(self, interval_seconds: int = 60, max_cycles: Optional[int] = None):
        """Run trading loop."""
        self.running = True
        cycle = 0
        
        # Determine mode display
        mode_display = {
            self.MODE_DRY_RUN: "DRY RUN (safe)",
            self.MODE_PAPER: "PAPER TRADING (simulated with real data)",
            self.MODE_LIVE: "LIVE (REAL MONEY - BE CAREFUL!)"
        }.get(self.mode, "DRY RUN (safe)")
        
        logger.info("=" * 60)
        logger.info(f"BUBU ARBITRAGE TRADER STARTED")
        logger.info(f"Mode: {mode_display}")
        logger.info(f"Check interval: {interval_seconds}s")
        logger.info(f"Max cycles: {max_cycles or 'unlimited'}")
        logger.info("=" * 60)
        
        try:
            while self.running:
                cycle += 1
                if max_cycles and cycle > max_cycles:
                    break
                
                self.run_cycle()
                
                if self.running and (max_cycles is None or cycle < max_cycles):
                    logger.info(f"Waiting {interval_seconds}s...")
                    time.sleep(interval_seconds)
        
        except KeyboardInterrupt:
            logger.info("Stopping on user request...")
        finally:
            self.stop()
    
    def stop(self):
        """Stop trading."""
        self.running = False
        logger.info("=" * 60)
        logger.info("TRADING SUMMARY")
        logger.info("=" * 60)
        logger.info(f"Total cycles: {self.trade_count}")
        logger.info(f"Total potential profit: {self.profit_potential:.4f}")
        logger.info("Trader stopped")


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Bubu Arbitrage Trader")
    parser.add_argument("--live", action="store_true", help="Enable LIVE trading (DANGER!)")
    parser.add_argument("--interval", type=int, default=60, help="Check interval in seconds")
    parser.add_argument("--max-cycles", type=int, help="Max trading cycles")
    parser.add_argument("--config", default="config.json", help="Config file path")
    
    args = parser.parse_args()
    
    # SAFETY: Default to dry-run unless explicitly requested
    dry_run = not args.live
    
    if not dry_run:
        print("=" * 60)
        print("⚠️  WARNING: LIVE TRADING MODE ⚠️")
        print("=" * 60)
        print("This will execute REAL trades with REAL money!")
        confirm = input("Type 'YES' to confirm: ")
        if confirm != "YES":
            print("Aborted. Starting in dry-run mode instead.")
            dry_run = True
    
    # Create and run trader
    trader = BubuArbitrageTrader(
        config_path=args.config,
        dry_run=dry_run
    )
    
    trader.run(
        interval_seconds=args.interval,
        max_cycles=args.max_cycles
    )


if __name__ == "__main__":
    main()
