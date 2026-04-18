# Kalshi Order Executor - Setup Guide

## Overview

**Kalshi Order Executor** is now ready to connect to Kalshi's trading API and execute orders.

### What's Been Built

| Component | Status | Description |
|-----------|--------|-------------|
| `kalshi_order_executor.py` | ✅ Built | Main executor class |
| `test_order_executor.py` | ✅ Built | Test script |
| `OrderRequest` | ✅ Built | Order data model |
| `KalshiOrderExecutor` | ✅ Built | API connection class |
| `Order types` | ✅ Built | Market/Limit, Buy/Sell |

---

## Setup Checklist

### 1. Save Private Key

**Create file:** `/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/kalshi_private_key.pem`

```bash
cat > kalshi_private_key.pem << 'EOF'
-----BEGIN PRIVATE KEY-----
MIIEvwIBADANBgkqhkiG9w0BAQEFAASCBKkwggSlAgEAAoIBAQC7...
-----END PRIVATE KEY-----
EOF
```

**Or with RSA format:**

```bash
cat > kalshi_private_key.pem << 'EOF'
-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEA2Z3q...
-----END RSA PRIVATE KEY-----
EOF
```

### 2. Verify API Key in Config

**File:** `config.json`

```json
{
  "api_keys": {
    "kalshi": {
      "api_key": "58cf35da-13c8-486a-a610-476191dae1ef",
      "api_secret": null
    }
  }
}
```

### 3. Test Import

```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/src
/usr/local/bin/python3 -c "from kalshi_order_executor import KalshiOrderExecutor; print('OK')"
```

---

## Test Script Usage

### Full Test (Find & Execute Arbitrage)

```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system
/usr/local/bin/python3 test_order_executor.py
```

### Direct Order Test (Specific Tickers)

```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system
/usr/local/bin/python3 test_order_executor.py \
  --ticker-a KXMVECROSSCATEGORY-S202612345A \
  --ticker-b KXMVESPORTSMULTIGAMEEXTEN-S202688888A
```

### Specify Tickers & Quantity

```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system
/usr/local/bin/python3 test_order_executor.py \
  --ticker-a KXMVECROSSCATEGORY-S202612345A \
  --ticker-b KXMVESPORTSMULTIGAMEEXTEN-S202688888A \
  --max-trades 5
```

---

## API Endpoints Available

| Endpoint | Function | Status |
|----------|----------|--------|
| `/portfolio/balance` | Get balance | ✅ Ready |
| `/portfolio/orders` | List orders | ✅ Ready |
| `/portfolio/orders/batched` | Batch orders | ✅ Ready |
| `/portfolio/orders/{id}` | Get/Cancel order | ✅ Ready |

---

## Order Types

### Market Order (Immediate)

```python
order = OrderRequest(
    ticker='MARKET_TICKER',
    side=OrderSide.BUY,
    order_type=OrderType.MARKET,
    quantity=1,
)
```

### Limit Order (Specify Price)

```python
order = OrderRequest(
    ticker='MARKET_TICKER',
    side=OrderSide.SELL,
    order_type=OrderType.LIMIT,
    quantity=1,
    price=5.0,  # Sell at $5.00
)
```

### Arbitrage Execution

```python
executor.execute_arbitrage_order(
    ticker_a='MARKET_A',
    ticker_b='MARKET_B',
    action='SELL_A_BUY_B',  # SELL high, BUY low
    quantity=1,
)
```

---

## Authentication

### RSA-PSS Signature Format

```
Message: <TIMESTAMP_MS> <HTTP_METHOD> <PATH>
Example: "1776173491690 GET /trade-api/v2/portfolio/orders"
```

**Signature Algorithm:** RSA-PSS + SHA256  
**Hash Function:** SHA256  
**Salt Length:** SHA256 digest size (32 bytes)

---

## Next Steps

### Step 1: Add Private Key

```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system
# Save your private key to kalshi_private_key.pem
```

### Step 2: Run Test

```bash
/usr/local/bin/python3 test_order_executor.py
```

### Step 3: Verify Orders

Check your Kalshi dashboard to see:
- Orders placed
- Order status
- Account balance changes

### Step 4: Monitor P&L

Track:
- Spread captured
- Fees paid
- Net profit

---

## Test Results Template

| Test | Status | Details |
|------|--------|---------|
| Import | ✅ | Module loads successfully |
| Auth | ⚠️ | Needs private key file |
| Portfolio | ⚠️ | Needs API permissions |
| Order Place | ⚠️ | Needs API permissions |
| Arbitrage | ⚠️ | Needs API permissions |

---

## Potential Issues

| Issue | Symptom | Solution |
|-------|---------|----------|
| `401 Unauthorized` | Order placement fails | API key permissions, verify signature |
| `Insufficient balance` | Balance check fails | Fund account or use simulation |
| `Order rejected` | Order not executed | Market may be closed |
| `SSL error` | Connection fails | SSL verification disabled |

---

## Success Criteria

### Full Test Passes When:

- ✅ Private key file exists
- ✅ API key is valid
- ✅ SSL connection works
- ✅ Portfolio balance check works
- ✅ Orders can be placed
- ✅ Order status can be checked

### First Live Trade When:

- ✅ All tests pass
- ✅ Balance > $10
- ✅ Order execution verified
- ✅ P&L tracking ready

---

## Code Files

| File | Lines | Description |
|------|-------|-------------|
| `kalshi_order_executor.py` | 17,198 | Main executor class |
| `test_order_executor.py` | 9,557 | Test script |
| `ORDER_EXECUTOR_START.md` | This file | Setup guide |

---

## Quick Start Summary

**1. Save private key:**
```bash
# Create kalshi_private_key.pem with your RSA private key
```

**2. Run test:**
```bash
cd arbitrage_system
/usr/local/bin/python3 test_order_executor.py
```

**3. Verify orders on Kalshi dashboard**

**4. If successful, scale to $50 trades**

---

**Status:** ✅ Code ready | ⚠️ Needs private key file | ⚠️ Needs API permissions  

**Ready to test!** Just add your private key and run the test script.
