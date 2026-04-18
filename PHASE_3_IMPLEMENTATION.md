# Phase 3: Polymarket Integration

**Date:** 2026-04-14  
**Status:** 🚧 In Progress  
**Goal:** Real-time Polymarket price feeds for cross-exchange arbitrage

---

## Overview

### Previous Phases

| Phase | Goal | Status |
|-------|------|--------|
| **Phase 1** | Same-exchange (Kalshi) event arbitrage | ✅ Complete |
| **Phase 2** | Kalshi live order execution | ✅ Complete (dry-run) |
| **Phase 3** | Polymarket real-time price feeds | 🚧 In Progress |
| **Phase 4** | Cross-exchange (Kalshi × Polymarket) | ⏳ Pending |

### This Phase Goal

**Phase 3:** Integrate real-time Polymarket price feeds via:
1. REST API (markets endpoint)
2. WebSocket (live order updates)
3. Real-time price data streaming

**Output:** Real-time price feeds for Kalshi × Polymarket arbitrage

---

## Architecture

### Data Flow

```
Polymarket (WebSocket/REST)
    ↓
Polymarket Market Fetcher
    ↓
Price Data Cache
    ↓
Arbitrage Engine
    ↓
Kalshi Price + Polymarket Price
    ↓
Cross-Exchange Opportunity Detection
    ↓
Order Execution (Kalshi Executor)
```

### Components to Build

| Component | File | Status |
|-----------|------|--------|
| **Polymarket Market Fetcher** | `polymarket_market_fetcher.py` | ⚠️ Partial (CSV only) |
| **Polymarket WebSocket Connector** | `polymarket_ws_client.py` | ❌ Not built yet |
| **Polymarket Price Cache** | `polymarket_price_cache.py` | ❌ Not built yet |
| **Cross-Exchange arbitrager** | `cross_exchange_arb.py` | ⚠️ Basic (no real prices) |
| **Polymarket API Auth** | `polymarket_auth.py` | ❌ Not built yet |

---

## Current State

### What We Have Now

| Component | Status | Details |
|-----------|--------|---------|
| **Polymarket Markets (CSV)** | ✅ Available | 49,678 markets in `poly_data/markets.csv` |
| **Polymarket Trades (CSV)** | ✅ Available | 82,164 trades in `poly_data/processed/trades.csv` |
| **Price Import (CSV)** | ✅ Working | Historical data from CSV |
| **Real-time WebSocket** | ❌ Missing | Need API credentials |
| **Cross-Exchange Arb** | ⚠️ Basic | No real-time prices |

### What We Need

| Component | Action | Priority |
|-----------|--------|----------|
| **API Credentials** | Get from Polymarket | HIGH |
| **WebSocket Key** | Generate or obtain | HIGH |
| **REST API Access** | Set up authentication | MEDIUM |
| **Price Cache** | Build in-memory cache | MEDIUM |
| **Event Matching** | Improve matching logic | LOW |

---

## API Access Plan

### Step 1: Get Polymarket API Credentials

**Option A: Project API Key (Recommended)**
```bash
# Visit: https://polymarket.com/developers
# Register application
# Get: API_KEY, API_SECRET
```

**Option B: Wallet Signing**
```bash
# Connect MetaMask/Wallet
# Sign message: "polymarket-api-auth:{timestamp}"
# Get: Authentication token
```

### Step 2: Test REST API Access

```python
# Test endpoint: gamma-api.polymarket.com/markets
# Headers: Authorization: Bearer YOUR_TOKEN
# Response: 200 OK with markets data
```

### Step 3: Test WebSocket Connection

```python
# Test endpoint: wss://gamma-api.polymarket.com/ws
# Auth header: Authorization: Bearer YOUR_TOKEN
# Subscribe to: orderUpdates, marketUpdates
```

---

## Implementation Tasks

### Task 1: Polymarket Auth Module

```python
# polymarket_auth.py

class PolymarketAuth:
    """Polymarket API authentication."""
    
    def __init__(self, api_key: str, api_secret: str):
        self.api_key = api_key
        self.api_secret = api_secret
    
    def get_auth_headers(self) -> Dict:
        """Get authorization headers for REST API."""
        timestamp = str(int(datetime.now().timestamp() * 1000))
        signature = self._sign_message(timestamp, "GET", "/markets")
        
        return {
            "x-market-api-key": self.api_key,
            "x-market-signature": signature,
            "x-market-timestamp": timestamp,
        }
    
    def get_websocket_token(self) -> str:
        """Get token for WebSocket connection."""
        # Implementation needed
        pass
```

### Task 2: Polymarket Market Fetcher (REST)

```python
# polymarket_rest_fetcher.py

class PolymarketRESTFetcher:
    """Fetch Polymarket markets via REST API."""
    
    def __init__(self, auth: PolymarketAuth):
        self.auth = auth
        self.base_url = "https://gamma-api.polymarket.com"
    
    def fetch_markets(self, limit: int = 100) -> List[Dict]:
        """Fetch markets from REST API."""
        endpoint = f"{self.base_url}/markets"
        headers = self.auth.get_auth_headers()
        
        response = requests.get(endpoint, headers=headers, params={"limit": limit})
        return response.json()
    
    def fetch_market_prices(self, market_id: str) -> Dict:
        """Fetch price data for specific market."""
        endpoint = f"{self.base_url}/markets/{market_id}"
        headers = self.auth.get_auth_headers()
        
        response = requests.get(endpoint, headers=headers)
        return response.json()
```

### Task 3: Polymarket WebSocket Client

```python
# polymarket_ws_client.py

import websockets
import json

class PolymarketWSClient:
    """WebSocket client for real-time Polymarket prices."""
    
    def __init__(self, auth: PolymarketAuth):
        self.auth = auth
        self.ws_url = "wss://gamma-api.polymarket.com/ws"
        self.websocket = None
        self.price_callback = None
        self.order_callback = None
    
    async def connect(self):
        """Connect to WebSocket."""
        headers = {"Authorization": f"Bearer {self.auth.get_websocket_token()}"}
        self.websocket = await websockets.connect(self.ws_url, extra_headers=headers)
    
    async def subscribe_to_markets(self, market_ids: List[str]):
        """Subscribe to price updates for markets."""
        subscription = {
            "type": "subscribe",
            "marketIds": market_ids,
            "events": ["orderUpdates", "marketUpdates"]
        }
        await self.websocket.send(json.dumps(subscription))
    
    async def listen(self):
        """Listen for incoming messages."""
        async for message in self.websocket:
            data = json.loads(message)
            await self._handle_message(data)
    
    async def _handle_message(self, data: Dict):
        """Handle incoming message."""
        if data["type"] == "orderUpdates":
            await self.on_order_update(data["order"])
        elif data["type"] == "marketUpdates":
            await self.on_market_update(data["market"])
    
    async def on_order_update(self, order: Dict):
        """Called when order updates."""
        if self.order_callback:
            await self.order_callback(order)
    
    async def on_market_update(self, market: Dict):
        """Called when market updates."""
        if self.price_callback:
            await self.price_callback(market)
```

### Task 4: Cross-Exchange Arbitrage Engine

```python
# cross_exchange_arb_v2.py

class CrossExchangeArbitrageEngine:
    """Cross-exchange arbitrage between Kalshi and Polymarket."""
    
    def __init__(
        self,
        kalshi_executor: KalshiOrderExecutor,
        polymarket_fetcher: PolymarketRESTFetcher,
        price_cache: PolymarketPriceCache,
    ):
        self.kalshi = kalshi_executor
        self.polymarket = polymarket_fetcher
        self.cache = price_cache
    
    def find_opportunities(self, max_markets: int = 20) -> List[ArbitrageOpportunity]:
        """Find cross-exchange arbitrage opportunities."""
        kalshi_markets = self.kalshi.fetch_markets()
        polymarket_markets = self.polymarket.fetch_markets(limit=max_markets)
        
        opportunities = []
        
        for kalshi_market in kalshi_markets:
            # Find matching Polymarket market
            matching_polymarket = self._find_matching_market(
                kalshi_market,
                polymarket_markets
            )
            
            if matching_polymarket:
                opportunity = self._calculate_arbitrage(
                    kalshi_market,
                    matching_polymarket
                )
                
                if opportunity and opportunity.spread >= 3.0:
                    opportunities.append(opportunity)
        
        return opportunities
    
    def _find_matching_market(self, kalshi_market: Dict, polymarket_markets: List[Dict]) -> Optional[Dict]:
        """Find matching Polymarket market for Kalshi market."""
        kalshi_title = kalshi_market.get("title", "")
        
        best_match = None
        best_score = 0
        
        for pm_market in polymarket_markets:
            pm_title = pm_market.get("question", "")
            score = self._calculate_match_score(kalshi_title, pm_title)
            
            if score > best_score and score >= 25:
                best_score = score
                best_match = pm_market
        
        return best_match
    
    def _calculate_arbitrage(self, kalshi: Dict, polymarket: Dict) -> Optional[ArbitrageOpportunity]:
        """Calculate arbitrage opportunity."""
        # Kalshi prices
        kalshi_yes = float(kalshi.get("yes_ask_dollars", 0))
        kalshi_no = float(kalshi.get("no_bid_dollars", 1))
        
        # Polymarket prices (from cache)
        pm_yes = self.cache.get_price(polymarket["id"], "YES")
        pm_no = self.cache.get_price(polymarket["id"], "NO")
        
        # Calculate spread
        if pm_yes > kalshi_yes and pm_no > kalshi_no:
            # Buy Kalshi, Sell Polymarket
            spread = ((pm_yes - kalshi_yes) / kalshi_yes) * 100
            return ArbitrageOpportunity(
                ticker_a=kalshi["id"],
                ticker_b=polymarket["id"],
                title_a=kalshi["title"],
                title_b=polymarket["question"],
                yes_a=kalshi_yes * 100,
                yes_b=pm_yes * 100,
                spread=spread,
                action="SELL_POLY_BUY_KALSHI"
            )
        
        return None
```

---

## Quick Start Guide

### Step 1: Get API Credentials

```bash
# Option A: Project API Key
# 1. Go to https://polymarket.com/developers
# 2. Register your application
# 3. Copy API_KEY and API_SECRET

# Option B: Wallet Signing (for real-time)
# 1. Connect your wallet (MetaMask)
# 2. Sign authentication message
# 3. Store authentication token
```

### Step 2: Save Credentials

```bash
# Add to config.json
{
    "api_keys": {
        "polymarket": {
            "api_key": "YOUR_API_KEY",
            "api_secret": "YOUR_API_SECRET",
            "wallet_private_key": "YOUR_WALLET_PRIVATE_KEY"  # Optional
        }
    }
}
```

### Step 3: Test REST API

```python
from polymarket_auth import PolymarketAuth
from polymarket_rest_fetcher import PolymarketRESTFetcher

auth = PolymarketAuth(api_key="YOUR_KEY", api_secret="YOUR_SECRET")
fetcher = PolymarketRESTFetcher(auth)

markets = fetcher.fetch_markets(limit=10)
print(f"Found {len(markets)} markets")
```

### Step 4: Test WebSocket

```python
from polymarket_ws_client import PolymarketWSClient
import asyncio

auth = PolymarketAuth(api_key="YOUR_KEY", api_secret="YOUR_SECRET")
client = PolymarketWSClient(auth)

async def main():
    await client.connect()
    await client.subscribe_to_markets(["MARKET_ID_1", "MARKET_ID_2"])
    await client.listen()

asyncio.run(main())
```

---

## Progress Tracker

| Task | Status | Notes |
|------|--------|-------|
| **Polymarket Auth** | ⏳ Todo | Need API credentials |
| **REST Fetcher** | ⏳ Todo | Test with credentials |
| **WebSocket Client** | ⏳ Todo | Test connection |
| **Price Cache** | ⏳ Todo | Implement caching |
| **Cross-Exchange Arb** | ⏳ Todo | Combine with Kalshi |
| **Event Matching** | ⏳ Todo | Improve title matching |
| **Testing** | ⏳ Todo | Test with real data |

---

## Current Status

| Component | Status | Blocking |
|-----------|--------|----------|
| **CSV Data** | ✅ Available | No (used for Phase 2) |
| **REST API** | ⚠️ Needs auth | Yes |
| **WebSocket** | ⚠️ Needs auth | Yes |
| **Cross-Exchange** | ⏳ Waiting | REST/WebSocket |
| **Real-Time Prices** | ⏳ Waiting | REST/WebSocket |

---

## next Steps

1. **Get Polymarket API Credentials**
   - Visit https://polymarket.com/developers
   - Register application
   - Get API_KEY and API_SECRET

2. **Test REST API Access**
   - Verify you can fetch markets
   - Check HTTP 200 responses
   - Test error handling

3. **Test WebSocket Connection**
   - Connect to `wss://gamma-api.polymarket.com/ws`
   - Subscribe to price updates
   - Verify low latency

4. **Build Real-Time Price Feed**
   - Implement WebSocket client
   - Add price cache
   - Integration with arbitrage engine

5. **Test Cross-Exchange Arbitrage**
   - Find Kalshi × Polymarket pairs
   - Verify opportunity detection
   - Test order execution pipeline

---

## Estimated Timeline

| Task | Time | Status |
|------|------|--------|
| API Credentials | 30 min | ⏳ Awaiting user |
| REST Fetcher | 1 hour | ⏳ Blocking |
| WebSocket Client | 2 hours | ⏳ Blocking |
| Price Cache | 1 hour | ⏳ Simple |
| Cross-Exchange Engine | 2 hours | ⏳ Blocking |
| Testing | 1 hour | ⏳ Simple |
| **Total** | **7 hours** | 🚧 In Progress |

---

## Files to Create

| File | Purpose | Priority |
|------|---------|----------|
| `polymarket_auth.py` | API authentication | HIGH |
| `polymarket_rest_fetcher.py` | REST market fetching | HIGH |
| `polymarket_ws_client.py` | WebSocket connector | HIGH |
| `polymarket_price_cache.py` | In-memory price cache | MEDIUM |
| `cross_exchange_arb_v2.py` | Cross-exchange engine | MEDIUM |
| `tests/test_polymarket_*.py` | Tests | LOW |

---

**Current Phase:** 🚧 **Phase 3: Polymarket Integration**  
**Status:** Awaiting API credentials to proceed  
**Next Action:** User provides Polymarket API credentials
