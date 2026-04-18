# Get Polymarket API Key - Quick Guide

**Date:** 2026-04-14  
**Status:** 🎯 **Ready to get API key**  

---

## Overview

Polymarket offers TWO ways to access their API:

| Method | Best For | Difficulty |
|--------|----------|------------|
| **1. Project API Key** | Automated trading, bots | Easy |
| **2. Wallet Signing** | Real-time trading, WebSocket | Medium |

---

## Method 1: Project API Key (Recommended for Beginners)

### Step 1: Register Application

1. Visit: https://polymarket.com/u/api-keys
2. Sign in with your account
3. Click "Create API Key"

### Step 2: Fill Application Form

```
Application Name: Bubu Arbitrage Bot
Description: Cross-exchange arbitrage between Kalshi and Polymarket
Use Case: Market data fetching and order execution
Website: (optional)
Callback URL: (optional)
```

### Step 3: Get Credentials

After approval, you'll receive:

```json
{
  "apiKey": "pk_live_xxxxxxxxxxxxxxxx",
  "apiSecret": "sk_live_xxxxxxxxxxxxxxxx",
  "endpoint": "https://gamma-api.polymarket.com"
}
```

**Save these securely!**

---

## Method 2: Wallet Signing (For Real-Time Trading)

### Step 1: Connect Wallet

1. Go to https://polymarket.com
2. Click "Connect Wallet"
3. Use MetaMask or compatible wallet
4. Ensure wallet has some USDC for trading

### Step 2: Get Authentication Token

```bash
# Sign message with your wallet
Message: "polymarket-api-auth"

# You'll get back a token:
Token: "eyJhbGciOiJIUzI1NiIs..."
```

### Step 3: Use Token in Headers

```python
headers = {
    "Authorization": f"Bearer {token}"
}
```

---

## Quick Test

Once you have the API key, test it:

```bash
# Test REST API
curl -H "Authorization: Bearer YOUR_API_KEY" \
     https://gamma-api.polymarket.com/markets?limit=1

# Expected response:
# [{"id": "...", "question": "...", "outcomes": [...]}]
```

---

## Save to Config

After getting credentials, add to:

```json
// arbitrage_system/config.json
{
  "api_keys": {
    "kalshi": {
      "api_key": "YOUR_KALSHI_KEY",
      "private_key_path": "kalshi_private_key.pem"
    },
    "polymarket": {
      "api_key": "pk_live_xxxxxxxx",
      "api_secret": "sk_live_xxxxxxxx",
      "endpoint": "https://gamma-api.polymarket.com",
      "ws_endpoint": "wss://gamma-api.polymarket.com/ws"
    }
  }
}
```

---

## Alternative: Python Script

I can create a script to help you get the API key automatically:

```python
# get_polymarket_key.py
# Interactive script to guide you through the process

print("=" * 60)
print("POLYMARKET API KEY SETUP")
print("=" * 60)
print()
print("Step 1: Visit https://polymarket.com/u/api-keys")
print("Step 2: Sign in and create API key")
print("Step 3: Enter credentials below:")
print()

api_key = input("API Key: ").strip()
api_secret = input("API Secret: ").strip()

# Save to config
# ... (script continues)
```

---

## Troubleshooting

| Error | Solution |
|-------|----------|
| "401 Unauthorized" | Check API key format, add "Bearer " prefix |
| "Rate limited" | Wait 1 minute, reduce request frequency |
| "Market not found" | Check market ID format |
| "Insufficient funds" | Deposit USDC to your Polymarket wallet |

---

## Timeline

| Task | Time | Status |
|------|------|--------|
| Apply for API key | 5 min | ⏳ Do this now |
| Wait for approval | 1-24 hours | ⏳ Usually instant |
| Test connection | 5 min | 📝 After key received |
| Build fetcher | 30 min | 🔧 Ready to code |
| Test integration | 30 min | 🔧 Ready to code |
| **Total** | **2-24 hours** | 🎯 **Goal: Today** |

---

## Next Steps After Getting Key

1. **Save key** to `config.json`
2. **Test** REST API connection
3. **Build** Polymarket fetcher (I'll do this)
4. **Test** WebSocket connection
5. **Integrate** with Kalshi arbitrage

---

## Action Required

**Go to:** https://polymarket.com/u/api-keys  
**Do:** Create API key  
**Then:** Send me the key (securely)  
**I'll:** Build the fetcher immediately

---

## Security Note

**⚠️ Keep your API secret safe!**

- Never commit to GitHub
- Never share in public chat
- Use environment variables if possible
- Rotate keys every 90 days

---

**Ready to get the API key? Let me know when you have it!** 🎯
