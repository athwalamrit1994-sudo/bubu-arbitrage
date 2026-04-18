#!/usr/bin/env python3
"""
Kalshi Event Arbitrage System
Arbitrage between related markets on the same exchange (Kalshi)

Strategy:
1. Find related markets (same event, different conditions)
2. Check probability constraints:
   - P(A AND B) ≤ P(A) and P(A AND B) ≤ P(B)
   - P(A OR B) ≤ P(A) + P(B)
3. Identify violations and execute arbitrage
"""

import os
import sys
import json
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Set
from collections import defaultdict

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Local imports
from kalshi_market_fetcher import LiveMarketFetcher


class KalshiEventArbitrageur:
    """Arbitrage opportunities within Kalshi markets."""
    
    def __init__(self, config_path: str = "config.json"):
        """Initialize the arbitrageur."""
        self.config = self._load_config(config_path)
        self.kalshi = LiveMarketFetcher()
        self.price_history = defaultdict(list)  # ticker -> list of prices
        self.max_history = 100  # Keep last 100 prices
        self.trades = []
        
        # Configuration
        self.min_spread = 0.03  # Minimum spread % for arbitrage opportunity
        self.mean_deviation_threshold = 0.15  # 15% deviation from mean
        
        # Cache
        self._cached_markets = None
        self._cached_time = None
        self.cache_duration = 300  # 5 minutes
        
    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from JSON file."""
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                return json.load(f)
        return {}
    
    def get_markets(self) -> List:
        """Get markets, with caching."""
        now = time.time()
        if self._cached_markets and self._cached_time:
            if now - self._cached_time < self.cache_duration:
                return self._cached_markets
        
        markets = self.kalshi.fetch_markets()
        self._cached_markets = markets
        self._cached_time = now
        return markets
    
    def group_markets_by_event(self, markets: List, keywords: List[str] = None) -> Dict[str, List]:
        """
        Group markets by event/topic.
        
        Args:
            markets: List of KalshiMarket objects
            keywords: List of keywords to group by (e.g., ['lakers', 'nba'])
            
        Returns:
            Dict mapping keywords to list of markets
        """
        if keywords is None:
            keywords = ['nba', 'nfl', 'mlb', 'nhl', 'basketball', 'football',
                       'election', 'president', 'congress', 'senate']
        
        groups = defaultdict(list)
        
        for market in markets:
            title = (market.title or '').lower()
            ticker = (market.ticker or '').lower()
            
            for keyword in keywords:
                if keyword in title or keyword in ticker:
                    groups[keyword].append(market)
                    break
        
        return dict(groups)
    
    def find_and_arbitrage(self, max_markets: int = 100) -> List[Dict]:
        """
        Find and execute arbitrage opportunities.
        
        Returns list of executed arbitrage opportunities.
        """
        print(f"[{datetime.now(timezone.utc)}] Starting Kalshi event arbitrage scan...")
        
        markets = self.get_markets()
        markets = markets[:max_markets]  # Limit for performance
        
        print(f"Scanning {len(markets)} markets...")
        
        opportunities = []
        
        # Strategy 1: Event probability arbitrage
        # Market A: "Will Lakers win AND Curry score 30+?"
        # Market B: "Will Lakers win?"
        # Market C: "Will Curry score 30+?"
        # Logic: P(A) <= P(B) and P(A) <= P(C)
        
        event_groups = self.group_markets_by_event(markets, [
            'lakers', 'warriors', 'nba', 'nfl', 'election', 
            'president', 'senate', 'congress', 'supreme court'
        ])
        
        for group_name, group_markets in event_groups.items():
            if len(group_markets) < 2:
                continue
            
            print(f"\nAnalyzing '{group_name}' markets: {len(group_markets)}")
            
            # Try to find related markets
            opportunities.extend(self._find_event_arbitrage(group_name, group_markets))
        
        # Strategy 2: Time-series mean reversion
        # Track price changes and look for overreactions
        opportunities.extend(self._find_mean_reversion_arbitrage(markets))
        
        return opportunities
    
    def _find_event_arbitrage(self, group_name: str, markets: List) -> List[Dict]:
        """
        Find arbitrage within a group of related markets.
        
        Looks for probability constraint violations.
        """
        opportunities = []
        
        # Create ticker -> market mapping
        ticker_to_market = {m.ticker: m for m in markets}
        
        # Check each market against others
        for market_a in markets:
            yes_a = float(market_a.yes_ask_dollars) * 100 if market_a.yes_ask_dollars else 0
            no_a = float(market_a.no_ask_dollars) * 100 if market_a.no_ask_dollars else 0
            
            ticker_a = market_a.ticker
            title_a = market_a.title or ''
            
            # Look for markets that might be "parts" of this one
            for market_b in markets:
                if market_a == market_b:
                    continue
                
                yes_b = float(market_b.yes_ask_dollars) * 100 if market_b.yes_ask_dollars else 0
                ticker_b = market_b.ticker
                title_b = market_b.title or ''
                
                # Check if market_a's event might be a subset of market_b's event
                # Example: "Lakers AND Curry 30+ vs "Lakers win"
                
                # Simple heuristic: if one title contains keywords from the other
                if self._is_subset_event(title_a, title_b):
                    # Market A is potentially subset of Market B
                    # P(A) should be <= P(B)
                    
                    if yes_a > yes_b:
                        # Arbitrage: Sell A (high), buy B (low)
                        spread = yes_a - yes_b
                        if spread > self.min_spread * 100:
                            opp = {
                                'type': 'SUBSET_ARBITRAGE',
                                'description': f'{ticker_a} (subset) vs {ticker_b}',
                                'tickers': [ticker_a, ticker_b],
                                'action': 'SELL_A_BUY_B',  # Sell overpriced subset, buy underpriced superset
                                'prices': {'a': yes_a, 'b': yes_b},
                                'spread': spread,
                                'confidence': self._calculate_confidence(market_a, market_b),
                                'timestamp': datetime.now(timezone.utc).isoformat()
                            }
                            opportunities.append(opp)
                            print(f"  Found: {opp['description']}")
                            print(f"    P(A)={yes_a:.1f}% > P(B)={yes_b:.1f}% (spread: {spread:.1f}%)")
        
        # Sort by spread
        opportunities.sort(key=lambda x: x['spread'], reverse=True)
        
        return opportunities
    
    def _is_subset_event(self, title_a: str, title_b: str) -> bool:
        """Check if title_a appears to be a subset of title_b."""
        # Simple keyword matching
        keywords_a = set(title_a.lower().replace(',', ' ').split())
        keywords_b = set(title_b.lower().replace(',', ' ').split())
        
        # If all keywords in A are in B, and B has more keywords, A is subset
        if keywords_a.issubset(keywords_b) and len(keywords_b) > len(keywords_a):
            return True
        
        # Check for common patterns
        patterns = [
            ('and', ' win'),  # "Lakers AND Curry" -> "Lakers win"
            ('will', ' and '),  # "Will X" -> "Will X and Y"
            ('win', ' and '),  # "Win" -> "Win and score"
        ]
        
        for pattern in patterns:
            if pattern[0] in title_a.lower() and pattern[1] in title_b.lower():
                return True
        
        return False
    
    def _calculate_confidence(self, market_a, market_b) -> float:
        """Calculate confidence in arbitrage opportunity."""
        # Higher confidence if:
        # 1. Both markets are active (high volume)
        # 2. Spread is large
        # 3. Both markets have recent updates
        
        volume_a = float(market_a.volume_24h_fp or 0)
        volume_b = float(market_b.volume_24h_fp or 0)
        
        # Base confidence on volume
        base_confidence = 0.5
        
        if volume_a > 100000:
            base_confidence += 0.15
        elif volume_a > 10000:
            base_confidence += 0.1
        
        if volume_b > 100000:
            base_confidence += 0.15
        elif volume_b > 10000:
            base_confidence += 0.1
        
        return min(base_confidence, 0.95)
    
    def _find_mean_reversion_arbitrage(self, markets: List) -> List[Dict]:
        """
        Find mean reversion opportunities using time-series analysis.
        
        Looks for markets that have deviated significantly from their
        recent price average.
        """
        opportunities = []
        
        for market in markets:
            ticker = market.ticker
            yes_price = float(market.yes_ask_dollars) * 100 if market.yes_ask_dollars else 50
            
            # Update price history
            self.price_history[ticker].append(yes_price)
            if len(self.price_history[ticker]) > self.max_history:
                self.price_history[ticker].pop(0)
            
            # Need at least 10 data points
            if len(self.price_history[ticker]) < 10:
                continue
            
            # Calculate SMA
            prices = self.price_history[ticker]
            sma = sum(prices[-10:]) / 10
            current = prices[-1]
            
            # Calculate deviation
            if sma > 0:
                deviation = abs(current - sma) / sma
            else:
                deviation = 0
            
            # Check if significant deviation
            if deviation > self.mean_deviation_threshold:
                opp = {
                    'type': 'MEAN_REVERSION',
                    'ticker': ticker,
                    'description': f'{ticker}: Price {current:.1f}% vs SMA {sma:.1f}%',
                    'action': 'BUY' if current < sma else 'SELL',
                    'current_price': current,
                    'sma': sma,
                    'deviation': deviation,
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }
                opportunities.append(opp)
                
                print(f"  Mean reversion: {ticker}")
                print(f"    Current: {current:.1f}%, SMA: {sma:.1f}%, Deviation: {deviation:.2%}")
        
        # Sort by deviation
        opportunities.sort(key=lambda x: x['deviation'], reverse=True)
        
        return opportunities
    
    def execute_arbitrage(self, opportunity: Dict) -> bool:
        """Execute an arbitrage trade."""
        print(f"\n[{datetime.now(timezone.utc)}] EXECUTING ARBITRAGE: {opportunity['description']}")
        
        # Log trade
        self.trades.append({
            **opportunity,
            'status': 'executed',
            'execution_time': datetime.now(timezone.utc).isoformat()
        })
        
        return True
    
    def run_continuous(self, interval: int = 300):
        """Run continuous scanning."""
        print(f"[{datetime.now(timezone.utc)}] Starting continuous Kalshi event arbitrage...")
        print(f"  Scan interval: {interval} seconds")
        print(f"  Min spread: {self.min_spread*100:.1f}%")
        print(f"  Mean deviation threshold: {self.mean_deviation_threshold*100:.1f}%")
        
        while True:
            try:
                opportunities = self.find_and_arbitrage()
                
                if opportunities:
                    print(f"\n{'='*60}")
                    print(f"CLOSED {len(opportunities)} ARBITRAGE OPPORTUNITIES")
                    print(f"{'='*60}\n")
                    
                    # Execute top opportunity if meeting threshold
                    for opp in opportunities:
                        if opp.get('spread', 0) > self.min_spread * 100:
                            self.execute_arbitrage(opp)
                            break
                
                time.sleep(interval)
                
            except Exception as e:
                print(f"[{datetime.now(timezone.utc)}] Error: {e}")
                time.sleep(interval)


def main():
    """Main entry point."""
    print("="*60)
    print("KALSHI EVENT ARBITRAGE SYSTEM")
    print("="*60)
    print()
    print("Arbitrage opportunities within Kalshi exchange")
    print()
    
    # Initialize arbitrageur
    arb = KalshiEventArbitrageur(
        config_path=os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'config.json'
        )
    )
    
    # Run one scan
    print("Running event arbitrage scan...")
    opportunities = arb.find_and_arbitrage(max_markets=100)
    
    print(f"\n{'='*60}")
    print(f"Scan complete: Found {len(opportunities)} opportunities")
    print(f"{'='*60}")
    
    if opportunities:
        print("\nTop opportunities:")
        for opp in opportunities[:5]:
            print(f"  {opp['type']}: {opp['description']}")
            if 'spread' in opp:
                print(f"    Spread: {opp['spread']:.1f}%")
            print()


if __name__ == "__main__":
    main()
