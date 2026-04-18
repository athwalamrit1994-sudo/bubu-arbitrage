#!/usr/bin/env python3
"""
Polymarket REST API Fetcher v2 - With Scrapling Anti-Bot
Bypass Cloudflare using Scrapling's stealth capabilities.
"""

import json
import time
from typing import Dict, List, Optional
from datetime import datetime

# Scrapling integration for anti-bot bypass
try:
    from scrapling import StealthBrowser
    SCRAPLING_AVAILABLE = True
except ImportError:
    SCRAPLING_AVAILABLE = False
    print("⚠️ Scrapling not available, using fallback")

import urllib.request
import urllib.error
import ssl


class PolymarketAuth:
    """Polymarket API authentication."""
    
    def __init__(self, api_key: str, api_secret: str):
        self.api_key = api_key
        self.api_secret = api_secret


class PolymarketRESTFetcherV2:
    """
    Fetch Polymarket markets using Scrapling for anti-bot bypass.
    Falls back to urllib if Scrapling not available.
    """
    
    def __init__(self, api_key: str, api_secret: str, verify_ssl: bool = True):
        self.auth = PolymarketAuth(api_key, api_secret)
        self.base_url = "https://gamma-api.polymarket.com"
        self._last_request_time = 0
        self._min_request_interval = 0.5  # 500ms between requests
        self._request_count = 0
        
        # Initialize Scrapling browser if available
        self.browser = None
        if SCRAPLING_AVAILABLE:
            try:
                self.browser = StealthBrowser()
                print(f"[{datetime.now()}] ✅ Scrapling browser initialized")
            except Exception as e:
                print(f"⚠️ Could not initialize Scrapling: {e}")
        
        # Fallback SSL context
        if verify_ssl:
            self.ssl_context = ssl.create_default_context()
        else:
            self.ssl_context = ssl._create_unverified_context()
    
    def _rate_limit(self):
        """Rate limit requests."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_request_interval:
            time.sleep(self._min_request_interval - elapsed)
        self._last_request_time = time.time()
    
    def fetch_markets_scrapling(self, limit: int = 100) -> List[Dict]:
        """
        Fetch markets using Scrapling (bypasses Cloudflare).
        
        Args:
            limit: Number of markets to fetch
            
        Returns:
            List of market dictionaries
        """
        if not self.browser:
            print("⚠️ Scrapling not available, using fallback")
            return []
        
        self._rate_limit()
        
        try:
            url = f"{self.base_url}/markets?limit={limit}"
            
            print(f"[{datetime.now()}] Fetching via Scrapling: {url[:50]}...")
            
            # Use Scrapling's stealth browser
            response = self.browser.get(url, headers={
                'Accept': 'application/json',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            
            # Parse response
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list):
                    print(f"✅ Scrapling fetched {len(data)} markets")
                    return data
                elif isinstance(data, dict) and 'markets' in data:
                    markets = data['markets']
                    print(f"✅ Scrapling fetched {len(markets)} markets")
                    return markets
            else:
                print(f"⚠️ Scrapling returned status {response.status_code}")
                
        except Exception as e:
            print(f"❌ Scrapling error: {e}")
        
        return []
    
    def fetch_markets_urllib(self, limit: int = 100) -> List[Dict]:
        """
        Fallback fetch using urllib (may hit Cloudflare).
        
        Args:
            limit: Number of markets to fetch
            
        Returns:
            List of market dictionaries
        """
        self._rate_limit()
        
        try:
            url = f"{self.base_url}/markets?limit={limit}"
            
            print(f"[{datetime.now()}] Fetching via urllib: {url[:50]}...")
            
            headers = {
                'Accept': 'application/json',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            req = urllib.request.Request(url, headers=headers)
            
            with urllib.request.urlopen(req, context=self.ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode())
                self._request_count += 1
                
                if isinstance(data, list):
                    print(f"✅ urllib fetched {len(data)} markets")
                    return data
                elif isinstance(data, dict) and 'markets' in data:
                    markets = data['markets']
                    print(f"✅ urllib fetched {len(markets)} markets")
                    return markets
                    
        except urllib.error.HTTPError as e:
            if e.code == 403:
                print(f"❌ HTTP 403: Cloudflare blocking (try Scrapling)")
            else:
                print(f"❌ HTTP {e.code}: {e.reason}")
        except Exception as e:
            print(f"❌ Error: {e}")
        
        return []
    
    def fetch_markets(self, limit: int = 100) -> List[Dict]:
        """
        Fetch markets with automatic fallback.
        
        Tries Scrapling first (bypasses Cloudflare),
        falls back to urllib if Scrapling unavailable.
        
        Args:
            limit: Number of markets to fetch
            
        Returns:
            List of market dictionaries
        """
        # Try Scrapling first (anti-bot)
        if SCRAPLING_AVAILABLE and self.browser:
            markets = self.fetch_markets_scrapling(limit)
            if markets:
                return markets
            print("⚠️ Scrapling failed, trying fallback...")
        
        # Fallback to urllib
        return self.fetch_markets_urllib(limit)


def test_fetcher_v2():
    """Test the new fetcher with Scrapling."""
    
    print("=" * 70)
    print("POLYMARKET FETCHER V2 - WITH SCRAPLING")
    print("=" * 70)
    print()
    
    # Load config
    config_path = "/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/config.json"
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    poly_config = config.get("api_keys", {}).get("polymarket", {})
    api_key = poly_config.get("api_key", "")
    api_secret = poly_config.get("api_secret", "")
    
    print(f"Scrapling available: {SCRAPLING_AVAILABLE}")
    print(f"API Key: {api_key[:20]}...")
    print()
    
    # Initialize fetcher
    fetcher = PolymarketRESTFetcherV2(api_key, api_secret, verify_ssl=False)
    
    # Test fetch
    print("Fetching markets...")
    markets = fetcher.fetch_markets(limit=5)
    
    if markets:
        print(f"\n✅ SUCCESS! Fetched {len(markets)} markets")
        print("\nFirst market:")
        print(f"  ID: {markets[0].get('id', 'N/A')[:40]}")
        print(f"  Question: {markets[0].get('question', 'N/A')[:50]}...")
    else:
        print("\n❌ Failed to fetch markets")
        print("\nTroubleshooting:")
        print("  1. Check API key is valid")
        print("  2. Verify Scrapling is installed")
        print("  3. Try with VPN (Cloudflare regional blocks)")
    
    print()
    print(f"Total requests: {fetcher._request_count}")


if __name__ == "__main__":
    test_fetcher_v2()
