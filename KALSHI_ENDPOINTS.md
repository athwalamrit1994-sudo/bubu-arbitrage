# KALSHI API ENDPOINTS - COMPLETE LIST

## REST API Base URL
```
https://api.elections.kalshi.com/trade-api/v2
```

---

## PUBLIC ENDPOINTS (No Auth Required)

| Method | Endpoint | Description | Status |
|--------|----------|-------------|--------|
| GET | `/exchange/status` | Exchange health and trading status | ✅ Working |
| GET | `/exchange/schedule` | Exchange schedule | ✅ Working |
| GET | `/exchange/announcements` | Exchange announcements | ✅ Working |
| GET | `/markets` | List active markets | ✅ Working (98+ markets) |
| GET | `/historical/markets` | List historical markets | ✅ Working |
| GET | `/markets/{ticker}` | Get specific market details | ✅ Working |
| GET | `/markets/orderbooks` | Get order books for multiple markets | ✅ Working |
| GET | `/markets/trades` | Recent market trades | ✅ Working |
| GET | `/historical/markets/{ticker}/candlesticks` | Historical candlesticks | ✅ Working |

---

## AUTHENTICATED ENDPOINTS (Requires API Key + Signature)

| Method | Endpoint | Description | Auth Status |
|--------|----------|-------------|-------------|
| GET | `/portfolio/orders` | List orders | ⚠️ 401 |
| GET | `/portfolio/orders/{order_id}` | Get order details | ⚠️ 401 |
| POST | `/portfolio/orders/batched` | Batch order creation | ⚠️ 401 |
| GET | `/portfolio/balance` | Account balance | ⚠️ 401 |
| GET | `/portfolio/subaccounts` | List subaccounts | ⚠️ 401 |
| GET | `/portfolio/order_groups` | List order groups | ⚠️ 401 |

---

## WEBSOCKET ENDPOINTS

| URL | Auth | Description | Status |
|-----|------|-------------|--------|
| `wss://api.elections.kalshi.com/trade-api/ws/v2` | Required | Main WebSocket endpoint | ⚠️ 401 Auth Fails |
| `wss://demo-api.kalshi.co/trade-api/ws/v2` | Required | Demo environment | ⚠️ 401 Auth Fails |

### WebSocket Channels
- `/orderbook_delta` - Order book updates
- `/ticker` - Ticker updates
- `/trade` - Trade executions
- `/fill` - Order fills
- `/market_positions` - Market positions
- `/market_lifecycle_v2` - Market lifecycle events
- `/user_orders` - User order updates
- `/communications` - Communication messages
- `/control_frames` - Control frames
- `/order_group_updates` - Order group updates

---

## API CONFIGURATION

| Setting | Value |
|---------|-------|
| Config File | `/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/config.json` |
| API Key ID | `58cf35da-13c8-486a-a610-476191dae1ef` |
| Private Key | Provided (RSA 2048-bit) |
| REST Base | `https://api.elections.kalshi.com/trade-api/v2` |
| WebSocket URL | `wss://api.elections.kalshi.com/trade-api/ws/v2` |

---

## AUTHENTICATION FORMAT

### REST API
```
Authorization: Bearer <api_key_id>
```

### WebSocket
```
KALSHI-ACCESS-KEY: <api_key_id>
KALSHI-ACCESS-SIGNATURE: <base64_pss_signature>
KALSHI-ACCESS-TIMESTAMP: <unix_ms_timestamp>
```

### Message to Sign
```
<TIMESTAMP_MS> <HTTP_METHOD> <PATH>
Example: "1776173491690 GET /trade-api/ws/v2"
```

---

## CURRENT STATUS

| Component | Status |
|-----------|--------|
| Public REST API | ✅ Working |
| Live Markets | ✅ 98+ active markets accessible |
| Simulation Mode | ✅ 55/55 tests passing |
| WebSocket Connection | ⚠️ Requiring API permissions |
| Order Placement | ⚠️ Requires trading account |

---

## FILES CREATED

| File | Purpose |
|------|---------|
| `arbitrage_system/src/kalshi_market_fetcher.py` | Live market data fetching |
| `arbitrage_system/src/kalshi_ws_client.py` | WebSocket client with auth |
| `test_kalshi_ws_final.py` | WebSocket auth test script |
| `WEBSOCKET_AUTH_FOUND.md` | Auth analysis documentation |
| `KALSHI_API_DISCOVERY.md` | API endpoint discovery |
| `KALSHI_LIVE_MARKETS.md` | Live markets documentation |

---

**Last Updated:** 2026-04-14  
**API Key Status:** Read-only (public data access)  
**WebSocket Access:** Requires trading account permissions  
**Next Step:** Contact Kalshi support to enable WebSocket access for API key
