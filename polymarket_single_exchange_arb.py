"""
Polymarket Single-Exchange Arbitrage Engine

Strategy: Event-based probability sum arbitrage
- Events have multiple markets with nested/cumulative timeframes
- Buy ALL YES contracts in an event group
- If sum < 1.0, arbitrage exists

Example:
  Event: "MicroStrategy sells Bitcoin"
  Markets:
    - by 2025: $0.00
    - by Dec 2026: $0.11  
    - by Mar 2026: $0.00
    - by Jun 2026: $0.03
  Sum: $0.14
  Profit: 1.0 - 0.14 = 86% (minus fees)
"""

import json
import urllib.request
import ssl
import logging
from dataclasses import dataclass
from typing import List, Dict, Optional

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class ArbitrageOpportunity:
    event_title: str
    event_slug: str
    total_ask: float
    total_bid: float
    profit_pct: float
    num_markets: int
    markets: List[Dict]
    
    def to_dict(self):
        return {
            "event": self.event_title,
            "profit_pct": round(self.profit_pct * 100, 2),
            "total_ask": self.total_ask,
            "market_count": self.num_markets,
            "markets": [{"id": m["id"], "q": m["question"][:50], "ask": m["bestAsk"]} 
                       for m in self.markets]
        }


class PolymarketSingleExchangeArbitrage:
    """Single-exchange arbitrage detector for Polymarket"""
    
    API_BASE = "https://gamma-api.polymarket.com"
    
    def __init__(self, min_profit_pct: float = 0.05, min_liquidity: float = 100):
        self.min_profit_pct = min_profit_pct
        self.min_liquidity = min_liquidity
        self.ssl_ctx = ssl.create_default_context()
        
    def _fetch_events(self, limit: int = 500) -> List[Dict]:
        """Fetch active events from Polymarket"""
        url = f"{self.API_BASE}/events?closed=false&active=true&limit={limit}"
        req = urllib.request.Request(url)
        req.add_header('User-Agent', 
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        
        try:
            with urllib.request.urlopen(req, timeout=30, context=self.ssl_ctx) as resp:
                data = json.loads(resp.read())
                return data if isinstance(data, list) else []
        except Exception as e:
            logger.error(f"Failed to fetch events: {e}")
            return []
    
    def _calculate_event_arbitrage(self, event: Dict) -> Optional[ArbitrageOpportunity]:
        """Calculate if arbitrage exists within an event"""
        markets = event.get("markets", [])
        
        if len(markets) < 2:
            return None
        
        valid_markets = []
        total_ask = 0.0
        
        for m in markets:
            ask = m.get("bestAsk")
            if ask and float(ask) > 0:
                valid_markets.append({
                    "id": m.get("id"),
                    "question": m.get("question", ""),
                    "bestAsk": float(ask),
                    "bestBid": m.get("bestBid", 0),
                    "liquidity": m.get("liquidity", 0)
                })
                total_ask += float(ask)
        
        if len(valid_markets) < 2:
            return None
        
        # Profit if buying ALL YES (sum must be < 1.0)
        profit = 1.0 - total_ask
        profit_pct = profit / 1.0 if total_ask < 1.0 else 0
        
        if profit_pct >= self.min_profit_pct:
            return ArbitrageOpportunity(
                event_title=event.get("title", "Unknown"),
                event_slug=event.get("slug", ""),
                total_ask=round(total_ask, 4),
                total_bid=sum(m.get("bestBid", 0) or 0 for m in valid_markets),
                profit_pct=profit_pct,
                num_markets=len(valid_markets),
                markets=valid_markets
            )
        
        return None
    
    def scan_for_arbitrage(self) -> List[ArbitrageOpportunity]:
        """Scan all events for arbitrage opportunities"""
        events = self._fetch_events(limit=500)
        logger.info(f"Fetched {len(events)} events")
        
        opportunities = []
        events_with_multiple_markets = 0
        
        for event in events:
            markets = event.get("markets", [])
            if len(markets) >= 2:
                events_with_multiple_markets += 1
            
            opp = self._calculate_event_arbitrage(event)
            if opp:
                opportunities.append(opp)
        
        logger.info(f"Found {len(opportunities)} arbitrage opportunities out of {events_with_multiple_markets} multi-market events")
        return sorted(opportunities, key=lambda x: -x.profit_pct)
    
    def execute_paper_trade(self, opportunity: ArbitrageOpportunity) -> Dict:
        """Simulate executing arbitrage trade"""
        total_cost = opportunity.total_ask
        potential_payout = 1.0
        fees = 0.02  # Assume 2% trading fees
        
        net_profit = potential_payout - total_cost - fees
        
        return {
            "status": "PAPER_TRADE",
            "event": opportunity.event_title,
            "total_cost": total_cost,
            "potential_payout": potential_payout,
            "fees": fees,
            "net_profit": net_profit,
            "roi_pct": (net_profit / total_cost * 100) if total_cost > 0 else 0,
            "markets": len(opportunity.markets)
        }


def main():
    """Main execution"""
    engine = PolymarketSingleExchangeArbitrage(min_profit_pct=0.20)
    
    print("="*70)
    print("POLYMARKET SINGLE-EXCHANGE ARBITRAGE SCANNER")
    print("="*70)
    print()
    print("Strategy: Event-based probability sum arbitrage")
    print("Logic: Events have multiple nested timeframes")
    print("Arbitrage: Sum(Ask Prices) < 1.0 -> Guaranteed profit")
    print()
    
    opportunities = engine.scan_for_arbitrage()
    
    print(f"\n{len(opportunities)} ARBITRAGE OPPORTUNITIES DETECTED")
    print()
    
    top_opportunities = opportunities[:20]
    
    for i, opp in enumerate(top_opportunities, 1):
        print(f"{i}. {opp.event_title}")
        print(f"   Profit: {opp.profit_pct*100:.1f}% | Sum: {opp.total_ask:.2f} | {opp.num_markets} markets")
        
        # Show markets
        for m in opp.markets[:3]:
            print(f"      - {m['question'][:45]}... (${m['bestAsk']:.2f})")
        if len(opp.markets) > 3:
            print(f"      - ... and {len(opp.markets) - 3} more")
        print()
    
    # Paper trade simulation
    if opportunities:
        print("\n" + "="*70)
        print("PAPER TRADE SIMULATION (Top 5)")
        print("="*70)
        
        for opp in top_opportunities[:5]:
            trade = engine.execute_paper_trade(opp)
            print(f"\nEvent: {trade['event'][:50]}")
            print(f"  Cost: ${trade['total_cost']:.2f}")
            print(f"  Payout: ${trade['potential_payout']:.2f}")
            print(f"  Net Profit: ${trade['net_profit']:.2f} ({trade['roi_pct']:.1f}% ROI)")
    
    return opportunities


if __name__ == "__main__":
    results = main()
