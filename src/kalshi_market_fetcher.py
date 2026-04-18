#!/usr/bin/env python3
"""
Live Market Fetcher for Kalshi
Fetches active markets from Kalshi REST API
"""

import ssl
import urllib.request
import json
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass
from pydantic import BaseModel, field_validator


class KalshiMarket(BaseModel):
    """Kalshi market data model."""
    ticker: str
    title: Optional[str] = None
    status: str = "active"
    market_type: Optional[str] = None
    event_ticker: Optional[str] = None
    close_time: Optional[str] = None
    expiration_time: Optional[str] = None
    open_time: Optional[str] = None
    yes_ask_dollars: Optional[str] = None
    yes_bid_dollars: Optional[str] = None
    no_ask_dollars: Optional[str] = None
    no_bid_dollars: Optional[str] = None
    last_price_dollars: Optional[str] = None
    volume_24h_fp: Optional[str] = None
    open_interest_fp: Optional[str] = None
    price_ranges: Optional[List[Dict]] = None
    tick_size: Optional[int] = None
    created_time: Optional[str] = None
    
    @field_validator("ticker")
    @classmethod
    def check_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Ticker cannot be empty")
        return v.strip()


class LiveMarketFetcher:
    """Fetches live markets from Kalshi API."""
    
    REST_BASE = 'https://api.elections.kalshi.com/trade-api/v2'
    
    # SSL context (bypass cert verification)
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    
    def __init__(self):
        self._last_fetch_time: Optional[datetime] = None
        self._cached_markets: List[KalshiMarket] = []
        self._market_index: Dict[str, KalshiMarket] = {}
    
    def _fetch_markets_raw(self) -> List[Dict]:
        """Fetch raw markets from Kalshi API."""
        url = f'{self.REST_BASE}/markets'
        req = urllib.request.Request(url)
        
        with urllib.request.urlopen(req, context=self.ssl_context, timeout=10) as response:
            data = json.loads(response.read().decode())
            return data.get('markets', [])
    
    def fetch_markets(self, status: Optional[str] = None) -> List[KalshiMarket]:
        """Fetch markets from Kalshi API and return parsed list.
        
        Args:
            status: Filter by status ('active', 'initialized', 'finalized')
                   If None, returns all markets
        
        Returns:
            List of KalshiMarket objects
        """
        raw_markets = self._fetch_markets_raw()
        markets = [KalshiMarket(**m) for m in raw_markets]
        
        if status:
            markets = [m for m in markets if m.status == status]
        
        self._last_fetch_time = datetime.now()
        self._cached_markets = markets
        self._market_index = {m.ticker: m for m in markets}
        
        return markets
    
    def get_market(self, ticker: str) -> Optional[KalshiMarket]:
        """Get a specific market by ticker.
        
        Args:
            ticker: Market ticker symbol
        
        Returns:
            KalshiMarket object or None if not found
        """
        if not self._market_index:
            self.fetch_markets()
        
        return self._market_index.get(ticker)
    
    def get_active_markets(self) -> List[KalshiMarket]:
        """Get only active markets."""
        return self.fetch_markets(status='active')
    
    def get_cached_markets(self) -> List[KalshiMarket]:
        """Get cached markets (no API call)."""
        return self._cached_markets
    
    def get_market_count(self, status: Optional[str] = None) -> int:
        """Get count of markets.
        
        Args:
            status: Filter by status. If None, returns total.
        
        Returns:
            Count of markets
        """
        markets = self.get_cached_markets()
        if not markets:
            markets = self.fetch_markets()
        
        if status:
            return len([m for m in markets if m.status == status])
        return len(markets)
    
    def get_recently_created(self, hours: int = 24) -> List[KalshiMarket]:
        """Get markets created within last N hours."""
        if not self._last_fetch_time:
            self.fetch_markets()
        
        cutoff = self._last_fetch_time.timestamp() - (hours * 3600)
        
        recent = []
        for market in self._cached_markets:
            if market.created_time:
                try:
                    # Parse ISO format
                    created = datetime.fromisoformat(market.created_time.replace('Z', '+00:00'))
                    if created.timestamp() >= cutoff:
                        recent.append(market)
                except Exception:
                    continue
        
        return recent
    
    def get_markets_by_type(self, market_type: str) -> List[KalshiMarket]:
        """Get markets filtered by type."""
        if not self._cached_markets:
            self.fetch_markets()
        
        return [m for m in self._cached_markets if m.market_type == market_type]


def main():
    """Fetch and display live markets."""
    fetcher = LiveMarketFetcher()
    
    print("=== Kalshi Live Markets ===")
    print()
    
    active_markets = fetcher.get_active_markets()
    print(f"Active markets: {len(active_markets)}")
    print()
    
    # Show first 10
    for i, market in enumerate(active_markets[:10], 1):
        print(f"{i}. {market.ticker}")
        print(f"   Title: {market.title or 'N/A'}")
        print(f"   Status: {market.status}")
        if market.yes_ask_dollars or market.no_ask_dollars:
            print(f"   Prices: YES={market.yes_ask_dollars}, NO={market.no_ask_dollars}")
        print()
    
    # Summary
    print("=== Summary ===")
    print(f"Total active: {len(active_markets)}")
    print(f"Fetch time: {fetcher._last_fetch_time}")
    
    # Market types
    market_types = {}
    for m in active_markets:
        mt = m.market_type or 'unknown'
        market_types[mt] = market_types.get(mt, 0) + 1
    print(f"Market types: {market_types}")


if __name__ == "__main__":
    main()
