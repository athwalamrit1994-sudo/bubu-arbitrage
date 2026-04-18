# Kalshi Live Markets Access

**Date:** 2026-04-14  
**Access Method:** REST API (no authentication required)  
**Status:** ✅ Live market data accessible

---

## 📊 Access Endpoints

### Live Markets (Active)
```
Endpoint: https://api.elections.kalshi.com/trade-api/v2/markets
Authentication: None (public endpoint)
Response: List of active markets with ticker, status, titles, etc.
```

### Historical Markets
```
Endpoint: https://api.elections.kalshi.com/trade-api/v2/historical/markets
Authentication: None (public endpoint)
Response: List of finalized markets
```

---

## 📈 Market Data Available

### Fields per Market
| Field | Description |
|-------|-------------|
| `ticker` | Market identifier (e.g., `KXNBA...-XXXXX`) |
| `title` | Market description (e.g., "yes Boston,no Over 8.5 runs") |
| `status` | Market status (`active`, `initialized`, `finalized`) |
| `event_ticker` | Event identifier |
| `close_time` | Market closing time |
| `expiration_time` | Market expiration time |
| `market_type` | Market type (`binary`, `numeric`, etc.) |
| `yes_ask_dollars` | Yes ask price (if available) |
| `no_ask_dollars` | No ask price (if available) |
| `volume_24h_fp` | 24h trading volume |
| `open_interest_fp` | Open interest |

---

## 📊 Current Live Market Stats

```json
{
  "total_active_markets": 94,
  "market_types": ["binary"],
  "status_distribution": {
    "active": 94
  },
  "market_categories": [
    "KXMVESPORTSMULTIGAMEEXTENDED",
    "KXMVECROSSCATEGORY",
    "KXNBATOTAL",
    "KXMLBGAME",
    "KXNHLTOTAL"
  ]
}
```

---

## 🔗 WebSocket Connection

### Discovered Endpoint
```
WebSocket: wss://api.elections.kalshi.com/trade-api/ws/v2
Protocol: Custom JSON over WebSocket
Authentication: Required
```

### Authentication Required
The WebSocket connection requires authentication, which returns:
```
HTTP 401 Unauthorized: {"code":"token_authentication_failure","message":"token authentication failure"}
```

**Current API Key Status:**
- ✅ Public data endpoints work (`/markets`, `/historical/markets`)
- ❌ Authenticated endpoints return 401 (`/portfolio/orders`, etc.)

**Reason:** API key appears to be for read-only/public access only, not trading account.

---

## 🚀 Next Steps for Live Trading

### Option 1: Trading Account Required
To get full API access (including trades):
1. Create a Kalshi trading account
2. Request trading API credentials (OAuth or exchange-specific)
3. Use those credentials for WebSocket/authenticated REST endpoints

### Option 2: Use Existing Public Data
For arbitrage system without trading:
1. ✅ Fetch live markets: `GET /markets`
2. ✅ Fetch historical markets: `GET /historical/markets`
3. ❌ Cannot place orders (requires auth)
4. ⚠️ Can only monitor/simulate (simulation mode works)

---

## 📝 Code Examples

### Fetch Active Markets (Python)
```python
import ssl
import urllib.request
import json

ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE

REST_BASE = 'https://api.elections.kalshi.com/trade-api/v2'

# Get active markets
url = f'{REST_BASE}/markets'
req = urllib.request.Request(url)

with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
    data = json.loads(response.read().decode())
    markets = data.get('markets', [])
    
    print(f'Active markets: {len(markets)}')
    for m in markets:
        print(f'{m["ticker"]}: {m["title"][:60]}...')
```

### WebSocket Connection (Pseudocode)
```python
import websockets

ws_url = 'wss://api.elections.kalshi.com/trade-api/ws/v2'

# Connection requires authentication
# First need valid trading account credentials

async with websockets.connect(ws_url) as ws:
    # Send auth message
    await ws.send(json.dumps({
        "type": "authenticate",
        "api_key": "YOUR_API_KEY",
        "api_secret": "YOUR_API_SECRET"
    }))
    
    # Subscribe to order book updates
    await ws.send(json.dumps({
        "id": 1,
        "cmd": "subscribe",
        "params": {
            "channels": ["orderbook_delta", "ticker"],
            "send_initial_snapshot": True
        }
    }))
    
    # Listen for updates
    while True:
        message = await ws.recv()
        print(message)
```

---

## 📊 Market Categories

### 1. KXMVESPORTSMULTIGAMEEXTENDED
- Multi-sport markets
- Combines multiple events/teams
- Example: "yes Philadelphia,yes Boston,no Over 8.5 runs"

### 2. KXMVECROSSCATEGORY
- Cross-category markets
- Combines different sports (NBA/NHL/NFL/MLB)
- Example: "yes Arizona,yes Chicago C,yes Detroit"

### 3. Individual Sports
- KXNBA (NBA)
- KXNHL (NHL)
- KXMLB (MLB)
- KXNFL (NFL)

---

## ✅ Summary

| Aspect | Status |
|--------|--------|
| Live Markets Fetch | ✅ Working |
| REST API Access | ✅ Working (public endpoints) |
| WebSocket Access | ⚠️ Needs auth |
| Order Placement | ❌ Requires trading account |
| Arbitrage Simulation | ✅ Working |

**Current State:** Live market data accessible, but trading requires separate account credentials.

---

*Updated: 2026-04-14*  
*API Endpoint: https://api.elections.kalshi.com/trade-api/v2/markets*
