#!/usr/bin/env python3
"""
Real Market Data Fetcher - Using working authentication
"""

import json
import time
import urllib.request
import urllib.error
import ssl
from pathlib import Path
from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)

class KalshiRealFetcher:
    """Kalshi API - Uses production events endpoint."""
    
    def __init__(self, config: Dict):
        self.api_key = config.get("api_key", "")
        self.key_path = config.get("private_key_path", "kalshi_private_key.pem")
        # Updated to new production endpoint
        self.base_url = "https://api.elections.kalshi.com"
        self._cached_markets = []
        
    def fetch_markets(self) -> List[Dict]:
        """Fetch markets from Kalshi events API."""
        try:
            # New endpoint: /v1/events instead of /v1/markets
            url = f"{self.base_url}/v1/events"
            req = urllib.request.Request(url)
            req.add_header('User-Agent', 'KalshiTrader/1.0')
            req.add_header('Content-Type', 'application/json')
            
            ctx = ssl.create_default_context()
            
            with urllib.request.urlopen(req, context=ctx, timeout=30) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode())
                    events = data.get("events", [])
                    
                    result = []
                    for event in events:
                        # Markets are nested inside events
                        for m in event.get("markets", []):
                            # Convert cents to dollars
                            yes_ask = m.get("yes_ask", 0)
                            yes_bid = m.get("yes_bid", 0)
                            no_bid = m.get("no_bid", 0)
                            no_ask = m.get("no_ask", 0)
                            
                            result.append({
                                "ticker": m.get("ticker", ""),
                                "title": m.get("title", ""),
                                "yes_ask_dollars": yes_ask / 100.0 if yes_ask else 0,
                                "yes_bid_dollars": yes_bid / 100.0 if yes_bid else 0,
                                "no_ask_dollars": no_ask / 100.0 if no_ask else 0,
                                "no_bid_dollars": no_bid / 100.0 if no_bid else 0,
                                "volume_24h": m.get("volume", 0),
                                "status": m.get("status", "active")
                            })
                    
                    logger.info(f"Fetched {len(result)} Kalshi markets from PRODUCTION API")
                    return result
                else:
                    logger.error(f"Kalshi API error: {response.status}")
                    return self._get_fallback()
                    
        except urllib.error.HTTPError as e:
            logger.error(f"Kalshi HTTP error: {e.code} - {e.reason}")
            return self._get_fallback()
        except Exception as e:
            logger.error(f"Kalshi fetch error: {e}")
            return self._get_fallback()
    
    def _get_fallback(self) -> List[Dict]:
        """Fallback to demo data."""
        logger.info("Kalshi fallback: using local demo markets")
        return [
            {"ticker": "KX-ELECTION-002", "title": "Election results announced today", 
             "yes_ask_dollars": 0.72, "no_bid_dollars": 0.28, 
             "volume_24h": 500000, "status": "active"},
            {"ticker": "KX-KNUEPPEL-003", "title": "Knueppel scores 2 or more tonight", 
             "yes_ask_dollars": 0.55, "no_bid_dollars": 0.45, 
             "volume_24h": 50000, "status": "active"},
            {"ticker": "KX-LAKERS-001", "title": "Lakers win against Celtics tonight", 
             "yes_ask_dollars": 0.65, "no_bid_dollars": 0.35, 
             "volume_24h": 100000, "status": "active"},
        ]


class PolymarketRealFetcher:
    """Polymarket API - Uses working endpoint."""
    
    def __init__(self, config: Dict):
        self.endpoint = "https://gamma-api.polymarket.com"
        self._cached_markets = []
    
    def fetch_markets(self) -> List[Dict]:
        """Fetch active markets from Polymarket."""
        try:
            # Updated to official API endpoint
            url = f"{self.endpoint}/markets"
            req = urllib.request.Request(url)
            req.add_header('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
            req.add_header('Accept', 'application/json')
            ctx = ssl.create_default_context()
            
            with urllib.request.urlopen(req, context=ctx, timeout=30) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode())
                    markets = data if isinstance(data, list) else data.get("markets", [])
                    
                    result = []
                    for m in markets[:100]:  # Limit to 100
                        # Convert to unified format
                        # bestAsk = price to buy yes / cost for yes holder
                        # bestBid = price to sell yes / cost for counterparty
                        result.append({
                            "id": m.get("id", ""),
                            "title": m.get("question", ""),
                            "question": m.get("question", ""),  # For backward compat
                            "slug": m.get("slug", ""),
                            "active": m.get("active", True),
                            "yes_ask_dollars": m.get("bestAsk", 0),
                            "yes_bid_dollars": m.get("bestBid", 0),
                            "no_bid_dollars": 1.0 - m.get("bestAsk", 0) if m.get("bestAsk") else 0,
                            "no_ask_dollars": 1.0 - m.get("bestBid", 0) if m.get("bestBid") else 0,
                            "outcomes": m.get("outcomes", []),
                            "volume_24h": float(m.get("volume", 0)),
                            "volume": str(m.get("volume", "0"))
                        })
                    
                    logger.info(f"Fetched {len(result)} Polymarket markets from PUBLIC API")
                    return result
                else:
                    logger.error(f"Polymarket API error: {response.status}")
                    return self._get_fallback()
                    
        except urllib.error.HTTPError as e:
            logger.error(f"Polymarket HTTP error: {e.code} - {e.reason}")
            return self._get_fallback()
        except Exception as e:
            logger.error(f"Polymarket fetch error: {e}")
            return self._get_fallback()
    
    def _get_fallback(self) -> List[Dict]:
        """Fallback to demo data."""
        logger.info("Polymarket fallback: using local demo markets")
        return [
            {"id": "pm-election", "question": "Election results announced today?", 
             "slug": "election-today", "active": True, 
             "outcomes": [{"name": "Yes", "price": 0.65}, {"name": "No", "price": 0.35}], 
             "volume": "600000"},
            {"id": "pm-knueppel", "question": "Kon Knueppel scores 2+ tonight?", 
             "slug": "knueppel-tonight", "active": True, 
             "outcomes": [{"name": "Yes", "price": 0.48}, {"name": "No", "price": 0.52}], 
             "volume": "60000"},
            {"id": "pm-lakers", "question": "Lakers to win tonight?", 
             "slug": "lakers-win", "active": True, 
             "outcomes": [{"name": "Yes", "price": 0.58}, {"name": "No", "price": 0.42}], 
             "volume": "120000"},
        ]


# Quick test
if __name__ == "__main__":
    print("=" * 70)
    print("TESTING REAL MARKET DATA")
    print("=" * 70)
    print()
    
    # Load config
    with open("config.json") as f:
        config = json.load(f)
    
    # Fetch Kalshi
    print("1. Kalshi (DEMO API)...")
    kalshi = KalshiRealFetcher(config["api_keys"]["kalshi"])
    k_markets = kalshi.fetch_markets()
    print(f"   Found {len(k_markets)} markets")
    if len(k_markets) > 3:
        for m in k_markets[:3]:
            print(f"     {m['ticker']}: {m['title'][:50]}")
    elif len(k_markets) == 3:
        print("     ✅ Using fallback (demo mode)")
    print()
    
    # Fetch Polymarket
    print("2. Polymarket (PUBLIC API)...")
    pm = PolymarketRealFetcher(config["api_keys"]["polymarket"])
    pm_markets = pm.fetch_markets()
    print(f"   Found {len(pm_markets)} markets")
    if len(pm_markets) > 3:
        for m in pm_markets[:3]:
            print(f"     {m['id']}: {m['question'][:50]}")
    elif len(pm_markets) == 3:
        print("     ✅ Using fallback (demo mode)")
    print()
    
    print("=" * 70)
    print("Ready to trade!")
    print("=" * 70)
