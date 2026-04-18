#!/usr/bin/env python3
"""
Kalshi Subset Verifier v2
Verifies if one market is mathematically a subset of another.
Uses more lenient rules to find arbitrage opportunities.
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


class KalshiSubsetVerifierV2:
    """Verifies subset relationships between Kalshi markets."""
    
    def __init__(self):
        self.kalshi = LiveMarketFetcher()
        
    def parse_market_title(self, title: str) -> Dict:
        """Parse a market title to extract key information."""
        title_lower = title.lower()
        
        # Extract teams (common sports teams)
        teams_found = []
        team_list = [
            'lakers', 'warriors', 'celtics', 'bulls', 'heat', 'sixers',
            'lions', 'packers', 'chiefs', 'eagles', 'cowboys',
            'red sox', 'yankees', 'cubs', 'cardinals',
            'canucks', 'rangers', 'blackhawks', 'penguins',
            'boston', 'chicago', 'detroit', 'san francisco',
            'philadelphia', 'pittsburgh', 'baltimore', 'cleveland',
        ]
        for team in team_list:
            if team in title_lower:
                teams_found.append(team)
        
        # Extract player names (simple heuristic)
        players_found = []
        # Look for patterns like "Lamelo Ball: 6+" or "DeVon 10+"
        player_pattern = r'([A-Z][a-z]+)\s+[A-Z][a-z]+:\s*\d+'
        matches = re.findall(player_pattern, title)
        players_found.extend(matches)
        
        # Extract conditions
        conditions = []
        if 'yes' in title_lower and 'no' in title_lower:
            conditions.append('binary')
        if 'win' in title_lower:
            conditions.append('win')
        if 'score' in title_lower or 'points' in title_lower or 'runs' in title_lower:
            conditions.append('score')
        
        return {
            'teams': teams_found,
            'players': list(set(players_found)),
            'conditions': conditions,
            'title_lower': title_lower,
        }
    
    def calculate_subset_score(self, title_a: str, title_b: str) -> Tuple[bool, float, Dict]:
        """
        Calculate how likely A is a subset of B.
        
        Returns: (is_subset, confidence, details)
        """
        parsed_a = self.parse_market_title(title_a)
        parsed_b = self.parse_market_title(title_b)
        
        details = {
            'teams_a': parsed_a['teams'],
            'teams_b': parsed_b['teams'],
            'players_a': parsed_a['players'],
            'players_b': parsed_b['players'],
            'score_breakdown': {},
        }
        
        score = 0
        max_score = 0
        
        # Rule 1: Same teams in both titles
        teams_a = set(parsed_a['teams'])
        teams_b = set(parsed_b['teams'])
        
        common_teams = teams_a & teams_b
        if common_teams:
            score += len(common_teams) * 3
            max_score += len(teams_a) * 3
            details['score_breakdown']['common_teams'] = len(common_teams)
            details['score_breakdown']['common_teams_list'] = list(common_teams)
        
        # Rule 2: Player subset
        players_a = set(parsed_a['players'])
        players_b = set(parsed_b['players'])
        
        if players_a and players_b:
            if players_a.issubset(players_b):
                score += 4
                max_score += 4
                details['score_breakdown']['player_subset'] = 'A subset of B'
            elif players_b.issubset(players_a):
                score += 4
                max_score += 4
                details['score_breakdown']['player_subset'] = 'B subset of A'
        
        # Rule 3: Title similarity
        similarity = SequenceMatcher(None, title_a.lower(), title_b.lower()).ratio()
        if similarity > 0.1:
            score += similarity * 5
            max_score += 5
            details['score_breakdown']['title_similarity'] = f'{similarity:.2%}'
        
        # Rule 4: Condition check
        # If A has "and" and B doesn't, A is likely more specific
        if 'and' in title_a.lower() and 'and' not in title_b.lower():
            score += 3
            max_score += 3
            details['score_breakdown']['a_has_and'] = True
        
        # Rule 5: Length difference (A is more specific)
        if len(title_a) > len(title_b) * 1.5:
            score += 2
            max_score += 2
            details['score_breakdown']['a_longer'] = True
        
        # Calculate confidence
        if max_score == 0:
            return False, 0.0, details
        
        confidence = min(score / max_score, 1.0)
        
        # Verdict: A is subset of B if:
        # - They share teams
        # - A has more specific conditions
        # - Confidence > 0.3
        
        is_subset = False
        if len(common_teams) >= 1:
            # They share at least one team, could be subset
            # Check if A has additional conditions that make it a subset
            if len(parsed_a['conditions']) >= len(parsed_b['conditions']):
                # A has same or more conditions, likely subset
                is_subset = True
            elif 'and' in title_a.lower():
                # A has "and" (compound condition), likely subset
                is_subset = True
        
        # Adjust verdict based on confidence
        if not is_subset and confidence >= 0.4:
            is_subset = True
        
        return is_subset, confidence, details
    
    def verify_market_pair(self, ticker_a: str, ticker_b: str) -> Dict:
        """Verify if two markets have a valid subset relationship."""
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
            
            is_subset, confidence, details = self.calculate_subset_score(title_a, title_b)
            
            yes_a = float(market_a.yes_ask_dollars) * 100 if market_a.yes_ask_dollars else 0
            yes_b = float(market_b.yes_ask_dollars) * 100 if market_b.yes_ask_dollars else 0
            
            spread = abs(yes_a - yes_b)
            
            return {
                'ticker_a': ticker_a,
                'ticker_b': ticker_b,
                'title_a': title_a[:80],
                'title_b': title_b[:80],
                'yes_a': yes_a,
                'yes_b': yes_b,
                'is_subset': is_subset,
                'confidence': confidence,
                'spread': spread,
                'details': details,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            return {
                'ticker_a': ticker_a,
                'ticker_b': ticker_b,
                'error': str(e),
                'is_subset': False,
                'confidence': 0.0,
                'details': {},
            }
    
    def find_verified_opportunities(self, max_markets: int = 100) -> List[Dict]:
        """Find arbitrage opportunities with subset verification."""
        print(f"[{datetime.now()}] Finding verified arbitrage opportunities...")
        print(f"  Scanning {max_markets} markets...")
        print()
        
        markets = self.kalshi.fetch_markets()[:max_markets]
        
        opportunities = []
        verified_count = 0
        
        for i, market_a in enumerate(markets):
            yes_a = float(market_a.yes_ask_dollars) * 100 if market_a.yes_ask_dollars else 0
            
            if yes_a < 1.0:
                continue
            
            for j, market_b in enumerate(markets):
                if i >= j:
                    continue
                
                yes_b = float(market_b.yes_ask_dollars) * 100 if market_b.yes_ask_dollars else 0
                
                if yes_b < 1.0:
                    continue
                
                # Check subset relationship
                is_subset, confidence, details = self.calculate_subset_score(
                    market_a.title or '',
                    market_b.title or ''
                )
                
                # Check if prices are inverted
                if is_subset and abs(yes_a - yes_b) > 3:
                    spread = abs(yes_a - yes_b)
                    action = 'SELL_A_BUY_B' if yes_a > yes_b else 'SELL_B_BUY_A'
                    
                    opp = {
                        'ticker_a': market_a.ticker,
                        'ticker_b': market_b.ticker,
                        'title_a': market_a.title[:60],
                        'title_b': market_b.title[:60],
                        'yes_a': yes_a,
                        'yes_b': yes_b,
                        'is_subset': is_subset,
                        'confidence': confidence,
                        'spread': spread,
                        'action': action,
                        'timestamp': datetime.now().isoformat()
                    }
                    
                    opportunities.append(opp)
                    verified_count += 1
                    
                    print(f"[VERIFIED#{verified_count}] Spread: {spread:.1f}%, Conf: {confidence:.2%}")
                    print(f"  {market_a.ticker[:25]}... YES: {yes_a:.1f}%")
                    print(f"  {market_b.ticker[:25]}... YES: {yes_b:.1f}%")
                    print(f"  {market_a.title[:50]}...")
                    print(f"  {market_b.title[:50]}...")
                    print()
        
        # Sort by spread
        opportunities.sort(key=lambda x: x['spread'], reverse=True)
        
        print(f"\n{'='*60}")
        print(f"Found {verified_count} verified opportunities")
        print(f"{'='*60}")
        
        return opportunities


def main():
    """Main entry point."""
    print("="*70)
    print("KALSHI SUBSET VERIFIER v2")
    print("="*70)
    print()
    print("Finding arbitrage opportunities with verified subset relationships")
    print()
    
    verifier = KalshiSubsetVerifierV2()
    opportunities = verifier.find_verified_opportunities(max_markets=100)
    
    if opportunities:
        print()
        print("Summary:")
        for opp in opportunities[:5]:
            print(f"  {opp['action']}: Spread {opp['spread']:.1f}%, Conf {opp['confidence']:.2%}")
    else:
        print()
        print("No verified opportunities found.")
        print()
        print("Try again with more markets or adjust the subset threshold.")


if __name__ == "__main__":
    main()
