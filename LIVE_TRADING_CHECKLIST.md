# Live Trading Pre-Flight Checklist
## Bubu Arbitrage System v2.0

**System Status:** Hard Gates Approved ✅

---

## Mandatory Checks

### 1. Environment
- [ ] Production environment with internet access
- [ ] DNS resolution working (test: `nslookup api.electionmarkets.com`)
- [ ] Python 3.12+ with venv
- [ ] All dependencies installed (`pip install -r requirements.txt`)

### 2. API Credentials
- [ ] Kalshi API key environment variable set
- [ ] `export KALSHI_API_KEY="your-key-here"`
- [ ] Kalshi private key file exists: `kalshi_private_key.pem`
- [ ] Polymarket API key in config.json
- [ ] Polymarket API secret in config.json
- [ ] Polymarket relayer key in config.json
- [ ] Test API connectivity: `python -c "from src.real_market_fetchers import KalshiRealFetcher; print('OK')"`

### 3. Database
- [ ] SQLite database initialized OR PostgreSQL configured
- [ ] Run: `python -c "from src.db.models import init_db; init_db()"`
- [ ] Verify tables created

### 4. Paper Trading Validation
- [ ] Run paper trading for minimum 1 hour
- [ ] Verify real market data is fetched
- [ ] Check arbitrage opportunities detected
- [ ] Confirm no false positives
- [ ] Validate profit calculations match expectations

### 5. Risk Limits
- [ ] `max_drawdown` configured (default: 5%)
- [ ] `max_daily_loss` configured (default: $5000)
- [ ] `max_exposure` configured (default: $10000)
- [ ] `max_consecutive_loss` configured (default: 3)

### 6. Capital Requirements
- [ ] Kalshi account funded (recommend: $1000-5000 minimum)
- [ ] Polymarket wallet funded with USDC
- [ ] Gas fees available for Polymarket (ETH on Polygon)

### 7. Monitoring
- [ ] Log file writable: `logs/trading.log`
- [ ] Checkpoint directory writable: `checkpoints/`
- [ ] Metrics export configured (optional)

---

## Soft Checks (Recommended)

- [ ] Read exchange API documentation
- [ ] Understand Kalshi rate limits
- [ ] Understand Polymarket gas costs
- [ ] Review fee structure
- [ ] Set up alerting (optional)

---

## Go-Live Sequence

**Phase 1: Paper Trading (1-7 days)**
```bash
python production_trader.py --interval=60 --max-cycles=1000
```
- Monitor for 1 hour
- Check logs for errors
- Verify opportunities look realistic

**Phase 2: Micro Live Test ($100)**
```bash
python production_trader.py --live --interval=60 --max-cycles=1
```
- Type 'YES' to confirm
- Watch first trade closely
- Verify execution on both exchanges
- Check balances updated correctly

**Phase 3: Small Scale ($500-1000)**
```bash
python production_trader.py --live --interval=30
```
- Run for 1 day
- Review profit/loss
- Check circuit breaker triggers correctly

**Phase 4: Full Production**
- Scale up to target capital
- Monitor continuously
- Weekly reviews

---

## Abort Conditions (STOP if)

- [ ] Any single trade loses > $50
- [ ] Daily loss exceeds $1000
- [ ] Circuit breaker triggers unexpectedly
- [ ] API errors persist > 5 minutes
- [ ] Latency > 1000ms consistently
- [ ] Profit potential < 0.5% after fees

---

## Emergency Contacts/Support

- Kalshi API Support: support@kalshi.com
- Polymarket Discord: discord.gg/polymarket
- Hard Gates Checkpoint: `checkpoints/HARD_GATES_AUDIT-2026-04-16.checkpoint`

---

**System Ready:** YES (Hard Gates Approved)  
**Environment Ready:** CHECK NETWORK  
**Trader Ready:** YOUR DECISION
