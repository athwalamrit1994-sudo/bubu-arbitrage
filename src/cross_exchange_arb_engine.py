#!/usr/bin/env python3
"""
Cross-Exchange Arbitrage Engine - Phase 3
Find and execute arbitrage opportunities between Kalshi and Polymarket.
"""

import json
import time
import sys
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from difflib import SequenceMatcher

# Add parent directory to path
sys.path.insert(0, '/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system')

from src.kalshi_market_fetcher import kalshi_market_fetcher
from src.polymarket_rest_fetcher import PolymarketRESTFetcher


class CrossExchangeArbitrageEngine:
    """
    Detect and execute arbitrage between Kalshi and Polymarket.
    """
    
    def __init__(
        self,
        kalshi_config: Dict,
        polymarket_config: Dict,
        min_spread: float = 3.0,
        max_positions: int = 5,
        dry_run: bool = True,
    ):
        """
        Initialize cross-exchange arbitrage engine.
        
        Args:
            kalshi_config: Kalshi API configuration
            polymarket_config: Polymarket API configuration
            min_spread: Minimum spread percentage to trigger trade
            max_positions: Maximum concurrent positions
            dry_run: If True, simulate trades
        """
        self.min_spread = min_spread
        self.max_positions = max_positions
        self.dry_run = dry_run
        
        # Initialize fetchers
        print("Initializing fetchers...")
        self.kalshi_fetcher = kalshi_market_fetcher()
        self.polymarket_fetcher = PolymarketRESTFetcher(
            api_key=polymarket_config.get("api_key"),
            api_secret=polymarket_config.get("api_secret"),
            verify_ssl=False,  # For testing
        )
        
        # Tracking
        self.opportunities_found = []
        self.trades_executed = []
        self.match_cache = {}
        
        print(f"✅ Engine initialized")
        print(f"   Min spread: {min_spread}%")
        print(f"   Max positions: {max_positions}")
        print(f"   Dry run: {dry_run}")
    
    def fetch_all_markets(self, limit: int = 50) -> Tuple[List[Dict], List[Dict]]:
        """
        Fetch markets from both exchanges.
        
        Returns:
            (kalshi_markets, polymarket_markets)
        """
        print(f"\n[{datetime.now()}] Fetching markets...")
        
        # Fetch Kalshi markets
        print("  Fetching Kalshi markets...")
        kalshi_markets = self.kalshi_fetcher.fetch_markets()[:limit]
        print(f"  ✅ Found {len(kalshi_markets)} Kalshi markets")
        
        # Fetch Polymarket markets
        print("  Fetching Polymarket markets...")
        polymarket_markets = self.polymarket_fetcher.fetch_markets(limit=limit)
        print(f"  ✅ Found {len(polymarket_markets)} Polymarket markets")
        
        return kalshi_markets, polymarket_markets
    
    def match_markets(
        self,
        kalshi_markets: List[Dict],
        polymarket_markets: List[Dict],
        min_similarity: float = 0.6
    ) -> List[Tuple[Dict, Dict, float]]:
        """
        Match Kalshi markets with Polymarket markets.
        
        Args:
            kalshi_markets: List of Kalshi market dictionaries
            polymarket_markets: List of Polymarket market dictionaries
            min_similarity: Minimum similarity score (0-1)
        
        Returns:
            List of (kalshi_market, polymarket_market, similarity) tuples
        """
        print(f"\n[{datetime.now()}] Matching markets...")
        
        matches = []
        
        for k_market in kalshi_markets:
            k_title = k_market.get("title", "")
            k_ticker = k_market.get("ticker", "")
            
            best_match = None
            best_score = 0
            
            for p_market in polymarket_markets:
                p_question = p_market.get("question", "")
                p_slug = p_market.get("slug", "")
                
                # Calculate similarity
                score = self._calculate_match_score(k_title, k_question)
                
                if score > best_score and score >= min_similarity:
                    best_score = score
                    best_match = p_market
            
            if best_match:
                matches.append((k_market, best_match, best_score))
        
        print(f"  ✅ Found {len(matches)} potential matches")
        return matches
    
    def _calculate_match_score(self, title1: str, title2: str) -> float:
        """Calculate similarity score between two market titles."""
        # Normalize titles
        t1 = title1.lower().strip()
        t2 = title2.lower().strip()
        
        # Remove common suffixes/prefixes
        for suffix in ["?", ".", "!"]:
            t1 = t1.removesuffix(suffix) if t1.endswith(suffix) else t1
            t2 = t2.removesuffix(suffix) if t2.endswith(suffix) else t2
        
        # Calculate similarity using SequenceMatcher
        similarity = SequenceMatcher(None, t1, t2).ratio()
        
        # Boost score for keyword matches
        keywords1 = set(t1.split())
        keywords2 = set(t2.split())
        common_keywords = keywords1 & keywords2
        
        if len(keywords1) > 0:
            keyword_score = len(common_keywords) / max(len(keywords1), len(keywords2))
            similarity = (similarity * 0.7) + (keyword_score * 0.3)
        
        return similarity
    
    def calculate_arbitrage(
        self,
        kalshi_market: Dict,
        polymarket_market: Dict
    ) -> Optional[Dict]:
        """
        Calculate arbitrage opportunity between two markets.
        
        Args:
            kalshi_market: Kalshi market data
            polymarket_market: Polymarket market data
        
        Returns:
            Opportunity dict or None if no arbitrage
        """
        # Get prices from Kalshi
        k_yes_price = float(kalshi_market.get("yes_ask_dollars", 0))
        k_no_price = float(kalshi_market.get("no_ask_dollars", 1))
        
        # Get prices from Polymarket
        outcomes = polymarket_market.get("outcomes", [])
        p_yes_price = 0
        p_no_price = 0
        
        for outcome in outcomes:
            if outcome.get("name", "").lower() == "yes":
                p_yes_price = float(outcome.get("price", 0))
            elif outcome.get("name", "").lower() == "no":
                p_no_price = float(outcome.get("price", 0))
        
        # Calculate spreads
        opportunities = []
        
        # Scenario 1: Buy Kalshi YES, Sell Polymarket YES
        if p_yes_price > k_yes_price and k_yes_price > 0:
            spread = ((p_yes_price - k_yes_price) / k_yes_price) * 100
            if spread >= self.min_spread:
                opportunities.append({
                    "kalshi_market": kalshi_market,
                    "polymarket_market": polymarket_market,
                    "side_kalshi": "buy",
                    "side_polymarket": "sell",
                    "outcome": "Yes",
                    "kalshi_price": k_yes_price,
                    "polymarket_price": p_yes_price,
                    "spread": spread,
                    "action": "BUY_KALSHI_SELL_POLY",
                })
        
        # Scenario 2: Sell Kalshi YES, Buy Polymarket YES
        if k_yes_price > p_yes_price and p_yes_price > 0:
            spread = ((k_yes_price - p_yes_price) / p_yes_price) * 100
            if spread >= self.min_spread:
                opportunities.append({
                    "kalshi_market": kalshi_market,
                    "polymarket_market": polymarket_market,
                    "side_kalshi": "sell",
                    "side_polymarket": "buy",
                    "outcome": "Yes",
                    "kalshi_price": k_yes_price,
                    "polymarket_price": p_yes_price,
                    "spread": spread,
                    "action": "SELL_KALSHI_BUY_POLY",
                })
        
        # Return best opportunity
        if opportunities:
            return max(opportunities, key=lambda x: x["spread"])
        return None
    
    def find_opportunities(self, max_opportunities: int = 10) -> List[Dict]:
        """
        Find cross-exchange arbitrage opportunities.
        
        Args:
            max_opportunities: Maximum opportunities to return
        
        Returns:
            List of opportunity dictionaries
        """
        # Fetch markets
        kalshi_markets, polymarket_markets = self.fetch_all_markets(limit=30)
        
        if not kalshi_markets or not polymarket_markets:
            print("⚠️ No markets available")
            return []
        
        # Match markets
        matches = self.match_markets(kalshi_markets, polymarket_markets)
        
        # Calculate arbitrage for each match
        opportunities = []
        for kalshi_m, poly_m, similarity in matches:
            opp = self.calculate_arbitrage(kalshi_m, poly_m)
            if opp:
                opp["similarity"] = similarity
                opportunities.append(opp)
        
        # Sort by spread (highest first)
        opportunities.sort(key=lambda x: x["spread"], reverse=True)
        
        self.opportunities_found = opportunities[:max_opportunities]
        
        print(f"\n[{datetime.now()}] Found {len(opportunities)} cross-exchange opportunities")
        
        return self.opportunities_found
    
    def display_opportunities(self, opportunities: List[Dict]):
        """Display found opportunities."""
        if not opportunities:
            print("\nNo cross-exchange opportunities found")
            return
        
        print("\n" + "=" * 70)
        print("CROSS-EXCHANGE ARBITRAGE OPPORTUNITIES")
        print("=" * 70)
        
        for i, opp in enumerate(opportunities, 1):
            k_market = opp["kalshi_market"]
            p_market = opp["polymarket_market"]
            
            print(f"\nOpportunity #{i}")
            print(f"  Spread: {opp['spread']:.2f}%")
            print(f"  Action: {opp['action']}")
            print(f"  Outcome: {opp['outcome']}")
            print()
            print(f"  Kalshi:")
            print(f"    Ticker: {k_market.get('ticker', 'N/A')[:40]}...")
            print(f"    Price: {opp['kalshi_price']:.4f}")
            print(f"  Polymarket:")
            print(f"    ID: {p_market.get('id', 'N/A')[:40]}...")
            print(f"    Price: {opp['polymarket_price']:.4f}")
            print(f"  Similarity: {opp['similarity']:.1%}")


def test_cross_exchange_engine():
    """Test cross-exchange arbitrage engine."""
    
    print("=" * 70)
    print("CROSS-EXCHANGE ARBITRAGE ENGINE - PHASE 3")
    print("=" * 70)
    print()
    
    # Load config
    config_path = "/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/config.json"
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    kalshi_config = config.get("api_keys", {}).get("kalshi", {})
    poly_config = config.get("api_keys", {}).get("polymarket", {})
    
    # Initialize engine
    engine = CrossExchangeArbitrageEngine(
        kalshi_config=kalshi_config,
        polymarket_config=poly_config,
        min_spread=3.0,
        max_positions=5,
        dry_run=True,
    )
    
    # Find opportunities
    opportunities = engine.find_opportunities(max_opportunities=5)
    
    # Display results
    engine.display_opportunities(opportunities)
    
    print("\n" + "=" * 70)
    print("TEST COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    test_cross_exchange_engine()
