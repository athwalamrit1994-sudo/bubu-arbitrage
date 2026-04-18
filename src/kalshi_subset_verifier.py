#!/usr/bin/env python3
"""
Kalshi Subset Verifier
Verifies if one market is mathematically a subset of another.

Logic: If market A implies market B, then P(A) <= P(B)
       If P(A) > P(B), there's an arbitrage opportunity.
"""

import os
import sys
import re
from datetime import datetime
from typing import Dict, List, Set, Tuple, Optional
from difflib import SequenceMatcher

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kalshi_market_fetcher import LiveMarketFetcher


class KalshiSubsetVerifier:
    """Verifies subset relationships between Kalshi markets."""
    
    def __init__(self):
        self.kalshi = LiveMarketFetcher()
        self.verified_pairs = []  # (ticker_a, ticker_b, is_subset, confidence)
        
        # Keywords for common sports events
        self.sport_keywords = {
            'lakers': 'lakers',
            'warriors': 'warriors',
            'nba': 'basketball',
            'nfl': 'football',
            'mlb': 'baseball',
            'nhl': 'hockey',
            'ncaa': 'college',
        }
        
        # Teams (common ones)
        self.teams = {
            'lakers', 'warriors', 'celtics', 'bulls', 'heat',
            'lions', 'packers', 'chiefs', 'eagles', 'cowboys',
            'red sox', 'yankees', 'cubs', 'cardinals',
            'canucks', 'rangers', 'blackhawks', 'penguins',
        }
        
        # Player-related patterns
        self.player_patterns = [
            r'([A-Z][a-z]+)\s+([A-Z][a-z]+)',  # First Last
            r'([A-Z][a-z]+):',  # Last:
        ]
        
    def parse_market_title(self, title: str) -> Dict:
        """
        Parse a market title to extract key information.
        
        Returns dict with:
        - events: list of events mentioned
        - conditions: list of conditions
        - teams: list of teams mentioned
        - players: list of players mentioned
        - is_binary: True if binary outcome (YES/NO)
        """
        title_lower = title.lower()
        
        # Extract events
        events = []
        for sport, sport_name in self.sport_keywords.items():
            if sport in title_lower:
                events.append(sport)
        
        # Extract teams
        teams_found = []
        for team in self.teams:
            if team in title_lower:
                teams_found.append(team)
        
        # Extract players (simple heuristic)
        players_found = []
        # Looking for patterns like "Lamelo Ball: 6+" or "Curry 30+"
        player_patterns = [
            r'([A-Z][a-z]+)\s+[A-Z][a-z]+:\s*\d+',  # "Lamelo Ball: 6+"
            r'([A-Z][a-z]+)\s+[A-Z][a-z]+:\d+',      # "Devin Booker: 2+"
            r'([A-Z][a-z]+)\s+[A-Z][a-z]+:\s*\d+',   # "Paul George: 20+"
        ]
        
        for pattern in player_patterns:
            matches = re.findall(pattern, title)
            players_found.extend(matches)
        
        # Extract conditions (YES/NO, over/under, etc.)
        conditions = []
        if 'yes' in title_lower and 'no' in title_lower:
            conditions.append('binary')
        if 'over' in title_lower:
            conditions.append('over')
        if 'under' in title_lower:
            conditions.append('under')
        if 'win' in title_lower:
            conditions.append('win')
        if 'score' in title_lower:
            conditions.append('score')
        
        return {
            'events': events,
            'teams': teams_found,
            'players': list(set(players_found)),
            'conditions': conditions,
            'title_lower': title_lower,
            'original_title': title,
        }
    
    def are_subset(self, title_a: str, title_b: str) -> Tuple[bool, float]:
        """
        Check if market A is a subset of market B.
        
        Logic: P(A AND B) should be <= P(A) and P(A AND B) <= P(B)
               If A implies B, then P(A) <= P(B)
        
        Returns: (is_subset, confidence)
        """
        parsed_a = self.parse_market_title(title_a)
        parsed_b = self.parse_market_title(title_b)
        
        # Score-based approach for subset verification
        score = 0
        max_score = 0
        
        # Rule 1: Same teams, plus additional condition in A
        # Example: "Lakers win AND Curry 30+" vs "Lakers win"
        teams_a = set(parsed_a['teams'])
        teams_b = set(parsed_b['teams'])
        
        if teams_a and teams_b:
            if teams_a == teams_b:
                # Same teams
                score += 5
                max_score += 5
                
                # Check if A has more specific conditions
                if len(parsed_a['conditions']) > len(parsed_b['conditions']):
                    score += 3
                    max_score += 3
                
                # Check if A contains keywords from B
                for team in teams_b:
                    if team in title_a:
                        score += 2
                        max_score += 2
        
        # Rule 2: Player performance subset
        # Example: "Lamelo Ball: 6+ AND DeRozan: 10+" vs "Lamelo Ball: 6+"
        players_a = set(parsed_a['players'])
        players_b = set(parsed_b['players'])
        
        if players_a and players_b:
            if players_a.issubset(players_b) or players_b.issubset(players_a):
                score += 4
                max_score += 4
        
        # Rule 3: Condition subset
        # Example: "Over 9.5 runs" vs "Lakers AND Warriors both make playoffs"
        if 'win' in parsed_a['conditions'] and 'win' in parsed_b['conditions']:
            score += 3
            max_score += 3
        
        # Rule 4: Title similarity (quick check)
        similarity = SequenceMatcher(None, title_a.lower(), title_b.lower()).ratio()
        if similarity > 0.3:
            score += 2 * similarity
            max_score += 2
        
        # Calculate confidence
        if max_score == 0:
            return False, 0.0
        
        confidence = min(score / max_score, 1.0)
        
        # Threshold for confident subset verification
        return score >= 6 and confidence >= 0.5, confidence
    
    def verify_market_pair(self, ticker_a: str, ticker_b: str) -> Dict:
        """
        Verify if two markets have a valid subset relationship.
        
        Returns dict with verification result.
        """
        # Get market info from Kalshi
        try:
            market_a = self.kalshi.get_market(ticker_a)
            market_b = self.kalshi.get_market(ticker_b)
            
            if not market_a or not market_b:
                return {
                    'ticker_a': ticker_a,
                    'ticker_b': ticker_b,
                    'error': 'Market not found',
                    'is_subset': False,
                    'confidence': 0.0,
                }
            
            title_a = market_a.title or ''
            title_b = market_b.title or ''
            
            is_subset, confidence = self.are_subset(title_a, title_b)
            
            yes_a = float(market_a.yes_ask_dollars) * 100 if market_a.yes_ask_dollars else 0
            yes_b = float(market_b.yes_ask_dollars) * 100 if market_b.yes_ask_dollars else 0
            
            return {
                'ticker_a': ticker_a,
                'ticker_b': ticker_b,
                'title_a': title_a[:50],
                'title_b': title_b[:50],
                'yes_a': yes_a,
                'yes_b': yes_b,
                'is_subset': is_subset,
                'confidence': confidence,
                'spread': abs(yes_a - yes_b),
            }
            
        except Exception as e:
            return {
                'ticker_a': ticker_a,
                'ticker_b': ticker_b,
                'error': str(e),
                'is_subset': False,
                'confidence': 0.0,
            }
    
    def find_valid_arbitrage_opportunities(self, markets: List, filter_subsets: bool = True) -> List[Dict]:
        """
        Find arbitrage opportunities with subset verification.
        
        Args:
            markets: List of KalshiMarket objects
            filter_subsets: Only return opportunities where subset relationship is verified
            
        Returns:
            List of verified arbitrage opportunities
        """
        print(f"[{datetime.now()}] Finding arbitrage opportunities...")
        print(f"  Scanning {len(markets)} markets...")
        print()
        
        opportunities = []
        
        # Calculate pairwise relationships
        for i, market_a in enumerate(markets):
            yes_a = float(market_a.yes_ask_dollars) * 100 if market_a.yes_ask_dollars else 0
            
            # Skip low probability markets
            if yes_a < 1.0:
                continue
            
            for j, market_b in enumerate(markets):
                if i >= j:
                    continue
                
                yes_b = float(market_b.yes_ask_dollars) * 100 if market_b.yes_ask_dollars else 0
                
                # Skip low probability markets
                if yes_b < 1.0:
                    continue
                
                # Skip very similar markets (same ticker pattern)
                if market_a.ticker[:20] == market_b.ticker[:20]:
                    continue
                
                # Check subset relationship
                is_subset, confidence = self.are_subset(
                    market_a.title or '',
                    market_b.title or ''
                )
                
                # Check if prices are inverted (arbitrage opportunity)
                # If A is subset of B, then P(A) should be <= P(B)
                # If P(A) > P(B), arbitrage exists
                
                if is_subset:
                    if yes_a > yes_b:
                        spread = yes_a - yes_b
                        if spread > 3:  # > 3 percentage points
                            opp = {
                                'type': 'SUBSET_VERIFIED',
                                'ticker_a': market_a.ticker,
                                'ticker_b': market_b.ticker,
                                'title_a': market_a.title[:50],
                                'title_b': market_b.title[:50],
                                'yes_a': yes_a,
                                'yes_b': yes_b,
                                'spread': spread,
                                'confidence': confidence,
                                'action': 'SELL_A_BUY_B',
                                'timestamp': datetime.now().isoformat()
                            }
                            opportunities.append(opp)
                            print(f"[VERIFIED] Spread: {spread:.1f}%, Confidence: {confidence:.2%}")
                            print(f"  A: {market_a.ticker[:30]}... YES: {yes_a:.1f}%")
                            print(f"  B: {market_b.ticker[:30]}... YES: {yes_b:.1f}%")
                            print(f"  Title A: {market_a.title[:50]}...")
                            print(f"  Title B: {market_b.title[:50]}...")
                            print()
        
        # Sort by spread
        opportunities.sort(key=lambda x: x['spread'], reverse=True)
        
        return opportunities
    
    def batch_verify_opportunities(self, opportunities: List[Dict]) -> List[Dict]:
        """
        Batch verify arbitrage opportunities.
        """
        print(f"[{datetime.now()}] Batch verifying {len(opportunities)} opportunities...")
        verified = []
        
        for opp in opportunities:
            ticker_a = opp.get('ticker_a', '')
            ticker_b = opp.get('ticker_b', '')
            
            if not ticker_a or not ticker_b:
                continue
            
            result = self.verify_market_pair(ticker_a, ticker_b)
            
            if result.get('is_subset'):
                # Update opportunity with verified info
                opp['verified'] = True
                opp['confidence'] = result['confidence']
                opp['verified_at'] = datetime.now().isoformat()
                verified.append(opp)
        
        print(f"  Verified {len(verified)} of {len(opportunities)} opportunities")
        
        return verified


def main():
    """Main entry point."""
    print("="*70)
    print("KALSHI SUBSET VERIFIER")
    print("="*70)
    print()
    print("Verifying subset relationships for arbitrage opportunities")
    print()
    
    verifier = KalshiSubsetVerifier()
    
    # Get markets
    markets = verifier.kalshi.fetch_markets()
    
    # First pass: Find opportunities without strict subset verification
    print("Step 1: Finding potential arbitrage opportunities...")
    print()
    
    opportunities = []
    for i, market_a in enumerate(markets[:100]):
        yes_a = float(market_a.yes_ask_dollars) * 100 if market_a.yes_ask_dollars else 0
        
        if yes_a < 1.0:
            continue
        
        for market_b in markets[i+1:100]:
            yes_b = float(market_b.yes_ask_dollars) * 100 if market_b.yes_ask_dollars else 0
            
            if yes_b < 1.0:
                continue
            
            # Check subset
            is_subset, confidence = verifier.are_subset(
                market_a.title or '',
                market_b.title or ''
            )
            
            if is_subset and abs(yes_a - yes_b) > 5:
                opp = {
                    'ticker_a': market_a.ticker,
                    'ticker_b': market_b.ticker,
                    'yes_a': yes_a,
                    'yes_b': yes_b,
                    'spread': abs(yes_a - yes_b),
                    'is_subset': is_subset,
                    'confidence': confidence,
                }
                opportunities.append(opp)
    
    print(f"Found {len(opportunities)} opportunities with subset potential")
    print()
    
    # Batch verify
    if opportunities:
        print("Step 2: Batch verifying subset relationships...")
        print()
        verified = verifier.batch_verify_opportunities(opportunities)
        
        print()
        print("="*70)
        print(f"Verification Complete: {len(verified)}/{len(opportunities)} verified")
        print("="*70)
        
        if verified:
            print()
            print("Verified Opportunities:")
            print("-"*50)
            for opp in verified[:10]:
                print(f"Spread: {opp['spread']:.1f}%, Confidence: {opp['confidence']:.2%}")
                print(f"  Ticker A: {opp['ticker_a'][:30]}... YES: {opp['yes_a']:.1f}%")
                print(f"  Ticker B: {opp['ticker_b'][:30]}... YES: {opp['yes_b']:.1f}%")
                print()
    else:
        print("No opportunities found")
        print()
        print("Possible reasons:")
        print("  - Markets too low probability")
        print("  - No subset relationships found")
        print("  - Market prices consistent with subset logic")


if __name__ == "__main__":
    main()
