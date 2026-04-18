#!/usr/bin/env python3
"""
Simple Kalshi Arbitrage Scanner
Finds markets with inconsistent pricing using probability rules.

Key insight: If market A implies market B, then P(A) <= P(B)
Example: "Lakers win AND Curry 30+" implies "Lakers win"
So: YES_A should be <= YES_B
If YES_A > YES_B, there's an arbitrage opportunity!
"""

import os
import sys
from datetime import datetime, timezone
from typing import Dict, List, Tuple

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kalshi_market_fetcher import LiveMarketFetcher


def find_arbitrage_opportunities(max_markets: int = 200) -> List[Tuple]:
    """
    Find arbitrage opportunities in Kalshi markets.
    
    Logic: If market A is a subset of market B, then P(A) <= P(B)
    Example: "Lakers AND Curry 30+" implies "Lakers win"
    So: price_of_A <= price_of_B
    If price_of_A > price_of_B, arbitrage opportunity exists!
    """
    kf = LiveMarketFetcher()
    markets = kf.fetch_markets()[:max_markets]
    
    print(f"[{datetime.now(timezone.utc)}] Scanning {len(markets)} Kalshi markets...")
    print()
    
    opportunities = []
    
    # Group markets by common keywords
    keywords = ['lakers', 'warriors', 'nba', 'nfl', 'mlb', 'nhl',
                'election', 'president', 'senate', 'supreme', 'court']
    
    # Simple grouping: markets with similar titles
    for i, market_a in enumerate(markets):
        yes_a = float(market_a.yes_ask_dollars) * 100 if market_a.yes_ask_dollars else 0
        title_a = (market_a.title or '').lower()
        ticker_a = market_a.ticker
        
        # Skip very low probability markets
        if yes_a < 2.0:
            continue
        
        for j, market_b in enumerate(markets):
            if i >= j:  # Avoid duplicate pairs
                continue
            
            yes_b = float(market_b.yes_ask_dollars) * 100 if market_b.yes_ask_dollars else 0
            title_b = (market_b.title or '').lower()
            ticker_b = market_b.ticker
            
            # Skip very low probability markets
            if yes_b < 2.0:
                continue
            
            # Check if one might be subset of another
            # Heuristic: if title_a has more specific keywords than title_b
            is_subset = False
            
            # Check for subset patterns
            if 'and' in title_a and 'and' not in title_b:
                # "Lakers AND Curry 30+" vs "Lakers win"
                is_subset = True
            elif 'and' in title_b and 'and' not in title_a:
                # Reverse case
                is_subset = True
            elif len(title_a) > len(title_b) * 1.2:
                # A is significantly more specific than B
                is_subset = True
            
            if is_subset:
                # Probability constraint: P(A) <= P(B)
                # If P(A) > P(B), arbitrage opportunity
                
                spread = abs(yes_a - yes_b)
                
                if spread > 3:  # > 3 percentage points
                    if yes_a > yes_b:
                        action = f"SELL_A ({ticker_a[:30]}...) BUY_B ({ticker_b[:30]}...)"
                    else:
                        action = f"SELL_B ({ticker_b[:30]}...) BUY_A ({ticker_a[:30]}...)"
                    
                    opp = {
                        'type': 'SUBSET_ARBITRAGE',
                        'description': f'Subset arbitrage',
                        'ticker_a': ticker_a,
                        'ticker_b': ticker_b,
                        'title_a': title_a[:60],
                        'title_b': title_b[:60],
                        'ticker_a_yes': yes_a,
                        'ticker_b_yes': yes_b,
                        'spread': spread,
                        'action': action,
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
                    
                    opportunities.append(opp)
                    print(f"[ARBITRAGE] Spread: {spread:.1f}%")
                    print(f"  Ticker A: {ticker_a[:30]}...")
                    print(f"  Title A:  {title_a[:60]}")
                    print(f"  YES A:    {yes_a:.1f}%")
                    print(f"  Ticker B: {ticker_b[:30]}...")
                    print(f"  Title B:  {title_b[:60]}")
                    print(f"  YES B:    {yes_b:.1f}%")
                    print(f"  Action:   {action}")
                    print()
    
    # Sort by spread
    opportunities.sort(key=lambda x: x['spread'], reverse=True)
    
    return opportunities


def main():
    """Main entry point."""
    print("="*70)
    print("KALSHI ARBITRAGE SCANNER")
    print("="*70)
    print()
    print("Strategy: Find subset markets priced inefficiently relative to")
    print("          their supersets (probability constraint violations)")
    print()
    print("Example: If 'Lakers AND Curry 30+' > 'Lakers win', arbitrage!")
    print()
    print("="*70)
    print()
    
    opportunities = find_arbitrage_opportunities(max_markets=200)
    
    print("="*70)
    print(f"SCAN COMPLETE: Found {len(opportunities)} opportunities")
    print("="*70)
    
    if opportunities:
        print()
        print("Top Opportunities:")
        print("-"*40)
        for opp in opportunities[:5]:
            print(f"Spread: {opp['spread']:.1f}%")
            print(f"  Action: {opp['action']}")
            print()
    else:
        print()
        print("No arbitrage opportunities found.")
        print()
        print("Possible reasons:")
        print("  1. Markets are efficient (no arbitrage)")
        print("  2. No subset/superset relationships found")
        print("  3. All markets have very low probabilities")
        print()
        print("Recommendations:")
        print("  - Wait for higher volatility markets")
        print("  - Check back during major events")
        print("  - Consider time-series mean reversion_strategy")


if __name__ == "__main__":
    main()
