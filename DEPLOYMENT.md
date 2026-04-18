# Deployment Guide

**Version**: Bubu Arbitrage System v2.0  
**Last Updated**: 2026-04-17  
**Status**: Production Ready

---

## Quick Start

### 1. Prerequisites

- Python 3.11+
- Git
- Kalshi API credentials
- Polymarket wallet (optional)

### 2. Installation

```bash
# Clone repository
git clone <your-repo-url>
cd arbitrage_system

# Create virtual environment
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows

# Install dependencies
pip install -r requirements.txt
```

### 3. Configuration

Create `config.json`:

```json
{
  "exchanges": {
    "kalshi": {
      "api_key": "YOUR_KALSHI_API_KEY",
      "api_secret": "path/to/kalshi_private_key.pem"
    },
    "polymarket": {
      "wallet_address": "0x...",
      "private_key": "YOUR_WALLET_PRIVATE_KEY"
    }
  },
  "trading": {
    "mode": "dry_run",
    "max_position_size": 1000,
    "max_daily_loss": 100
  },
  "risk": {
    "max_drawdown_pct": 0.05,
    "position_limit": 10000
  }
}
```

**Security Note**: Never commit API keys to git. Use environment variables or secrets management.

### 4. Run Preflight Checks

```bash
python preflight.py config.json
```

Expected output:
- ✅ Configuration valid
- ✅ API credentials found
- ✅ Database ready
- ⏭️ Connectivity (may skip in restricted environment)

### 5. Start Trading

#### Paper Trading (Recommended First Step)
```bash
python production_trader.py --interval=60 --max-cycles=100
```

#### Live Trading
```bash
# Edit config.json: set "mode": "live"
python production_trader.py --interval=30
```

---

## Deployment Environments

### Development
```bash
python production_trader.py --interval=5 --max-cycles=10
```
Fast cycle time for testing, limited cycles.

### Paper Trading (Pre-Production)
```bash
python production_trader.py --interval=60
```
Uses real market data, simulates execution.

### Live Trading (Production)
```bash
# Ensure:
# 1. KALSHI_API_KEY exported
# 2. Wallet funded (for Polymarket)
# 3. config.json has mode: "live"
python production_trader.py --interval=30
```

---

## Monitoring

### Logs
```bash
tail -f trading.log
```

### Metrics (if Prometheus enabled)
```bash
curl http://localhost:9100/metrics
```

### Database
```bash
sqlite3 trading.db
.schema trades
SELECT * FROM trades ORDER BY timestamp DESC LIMIT 10;
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "Config not found" | Verify config.json exists and is valid JSON |
| "API key invalid" | Check Kalshi dashboard, regenerate keys |
| "Database locked" | Kill other processes: `lsof trading.db` |
| "Circuit breaker open" | Wait cooldown period; check trading.log |
| "No opportunities" | Normal - wait for market conditions |

---

## Maintenance

### Daily
- Review `trading.log` for errors
- Check `trading.db` for trade history

### Weekly
- Review PnL
- Adjust position sizes if needed
- Update risk limits based on performance

### Monthly
- Review strategy performance
- Update dependencies: `pip install -U -r requirements.txt`
- Rotate API keys

---

## Security Checklist

- [ ] API keys not in version control
- [ ] Database file permissions restricted (chmod 600)
- [ ] Log files rotated regularly
- [ ] Private key file encrypted at rest
- [ ] Access to server restricted

---

## Rollback Plan

If issues detected:

1. **Stop trading**: Ctrl+C or kill process
2. **Revert to dry-run**: Edit config.json
3. **Analyze logs**: Review trading.log
4. **Fix issues**: Update code or config
5. **Restart**: In dry-run mode first

---

## Support

- Documentation: `.bubu/docs/`
- Hard Gates: `.bubu/skills/hard-gates/SKILL.md`
- Issues: Check `AUDIT_REPORT.md` and `PRODUCTION_READINESS.md`

---

## Status

| Component | Status |
|-----------|--------|
| Core Trading | ✅ Production Ready |
| Kalshi Integration | ✅ Production Ready |
| Polymarket Integration | ✅ Production Ready |
| Risk Management | ✅ Production Ready |
| Circuit Breaker | ✅ Verified |
| Monitoring | ✅ Production Ready |

**Overall**: ✅ **APPROVED FOR PRODUCTION TRADING**
