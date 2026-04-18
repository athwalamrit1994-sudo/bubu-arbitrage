# Kalshi Order Executor Integration Guide

## Overview

**Kalshi Order Executor** connects to Kalshi's authenticated trading API to:
- Place single orders
- Place batch orders
- Cancel orders
- Check portfolio balance
- Execute arbitrage orders (SELL high, BUY low)

---

## Quick Start

### 1. Initialize Executor

```python
from kalshi_order_executor import KalshiOrderExecutor, OrderRequest, OrderSide, OrderType

executor = KalshiOrderExecutor(
    api_key='YOUR_API_KEY_ID',
    private_key_path='/path/to/your/private_key.pem'
)
```

### 2. Check Balance

```python
balance = executor.get_balance()
print(f"Account balance: ${balance:.2f}")
```

### 3. Place Order

```python
order = OrderRequest(
    ticker='KXMVESPORTSMULTIGAMEEXTEN-S202612345A',
    side=OrderSide.BUY,
    order_type=OrderType.MARKET,
    quantity=1,
    price=2.0,  # Optional for limit orders
)

result = executor.place_order(order)
if result:
    print(f"Order placed: {result.order_id}")
```

### 4. Execute Arbitrage

```python
success = executor.execute_arbitrage_order(
    ticker_a='KXMVESPORTSMULTIGAMEEXTEN-S202612345A',
    ticker_b='KXMVECROSSCATEGORY-S202688888A',
    action='SELL_A_BUY_B',  # SELL high, BUY low
    quantity=1,
)
```

---

## Authentication

### API Key Setup

Your API key is stored in `config.json`:

```json
{
  "api_keys": {
    "kalshi": {
      "api_key": "YOUR_API_KEY_ID",
      "api_secret": null
    }
  }
}
```

### Private Key

Private key must be in PEM format (PKCS#8 or PKCS#1):

```
-----BEGIN PRIVATE KEY-----
MIIEvwIBADANBgkqhkiG9w0BAQEFAASCBKkwggSlAgEAAoIBAQC7...
-----END PRIVATE KEY-----
```

Or:

```
-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEA2Z3q...
-----END RSA PRIVATE KEY-----
```

---

## Order Types

### Market Order (Immediate Execution)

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

### Order Side

- `OrderSide.BUY` - Buy order
- `OrderSide.SELL` - Sell order

### Order Type

- `OrderType.MARKET` - Market order (immediate)
- `OrderType.LIMIT` - Limit order (specify price)

---

## Arbitrage Execution

### Strategy: SELL High, BUY Low

```
Market A: YES = 6.0%  (underpriced)
Market B: YES = 60.0% (overpriced)

Action: SELL_BUY_B (SELL B, BUY A)
```

### Batch Execution

Executor places both orders in a single API call:

```python
executor.execute_arbitrage_order(
    ticker_a='KXMVESPORTSMULTIGAMEEXTEN-S202612345A',
    ticker_b='KXMVECROSSCATEGORY-S202688888A',
    action='SELL_A_BUY_B',  # SELL high (B), BUY low (A)
    quantity=1,
)
```

---

## Error Handling

### Insufficient Balance

```python
balance = executor.get_balance()
if balance < required_amount:
    print(f"Error: Insufficient balance: ${balance}")
    return False
```

### API Key Permissions

If you get `401 Unauthorized`:
1. Check API key has trading permissions
2. Verify private key matches public key in API
3. Ensure signature format is correct

### Order Placement Errors

```python
result = executor.place_order(order)
if result is None:
    print("Order placement failed")
else:
    print(f"Order placed: {result.order_id}")
```

---

## Full Example: Arbitrage Strategy

```python
#!/usr/bin/env python3
"""
Arbitrage Trading Bot for Kalshi
Find and execute verified arbitrage opportunities
"""

import json
from kalshi_order_executor import KalshiOrderExecutor
from kalshi_subset_verifier_v2 import KalshiSubsetVerifierV2


def main():
    # Load config
    with open('config.json', 'r') as f:
        config = json.load(f)
    
    api_key = config['api_keys']['kalshi']['api_key']
    private_key_path = '/path/to/private_key.pem'
    
    # Initialize executor
    executor = KalshiOrderExecutor(
        api_key=api_key,
        private_key_path=private_key_path,
    )
    
    # Initialize verifier
    verifier = KalshiSubsetVerifierV2()
    
    # Find verified opportunities
    print("Scanning for arbitrage opportunities...")
    opportunities = verifier.find_verified_opportunities(max_markets=50)
    
    print(f"Found {len(opportunities)} verified opportunities")
    
    # Execute trades
    for opp in opportunities:
        if opp['spread'] > 5:  # Only trade opportunities > 5%
            success = executor.execute_arbitrage_order(
                ticker_a=opp['ticker_a'],
                ticker_b=opp['ticker_b'],
                action=opp['action'],
                quantity=1,
            )
            
            if success:
                print(f"✓ Executed: {opp['Spread']:.1f}% spread")
            else:
                print(f"✗ Failed: {opp['Spread']:.1f}% spread")


if __name__ == '__main__':
    main()
```

---

## Testing

### Test with Small Amounts

1. Start with $10-50 trades
2. Verify order placement
3. Check order execution
4. Monitor settlements

### Debug Mode

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Check Logs

Executor logs:
- Order placement confirmations
- Balance updates
- Error messages

---

## API Endpoints Used

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/portfolio/orders` | POST | Place order |
| `/portfolio/orders/batched` | POST | Place batch orders |
| `/portfolio/orders` | GET | List orders |
| `/portfolio/orders/{id}` | GET | Get order details |
| `/portfolio/orders/{id}` | DELETE | Cancel order |
| `/portfolio/balance` | GET | Get account balance |
| `/portfolio/subaccounts` | GET | List subaccounts |

---

## Configuration

### Full Config Example

```json
{
  "api_keys": {
    "kalshi": {
      "api_key": "58cf35da-13c8-486a-a610-476191dae1ef",
      "api_secret": null
    },
    "polymarket": {
      "public_key": null,
      "secret_key": null
    }
  },
  
  "circuit_breaker": {
    "max_drawdown": 0.05,
    "max_daily_loss": 5000.0
  },
  
  "profit_threshold": {
    "min_net_spread": 0.005,
    "min_trades_per_hour": 1
  }
}
```

---

## Next Steps

1. **Connect private key** - Save private key to secure file
2. **Test with small amounts** - $10 trades first
3. **Find verified opportunities** - Use subset verifier
4. **Execute arbitrage** - SELL high, BUY low
5. **Monitor settlements** - Track P&L
6. **Scale up** - Increase trade size after proving profitability

---

## Support

### Common Issues

| Error | Solution |
|-------|----------|
| `401 Unauthorized` | API key permissions, verify signature |
| `Insufficient balance` | Check account balance |
| `Order rejected` | Market may be closed or suspended |
| `Rate limited` | Wait 1 second between requests |

### Debug Checklist

- [ ] API key has trading permissions
- [ ] Private key matches public key in API
- [ ] Signature format correct: `timestamp + "GET" + path`
- [ ] SSL certificate verification disabled
- [ ] Network connection working
- [ ] Sufficient account balance

---

**Status:** ✅ Builder ready for testing  
**Next:** Connect private key and test with $10 trades
