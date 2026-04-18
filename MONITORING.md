# Arbitrage System - Monitoring & Alerting Guide

## Date: 2026-04-14  
**Version:** v2.0  
**Status:** Production Ready

---

## 📊 Key Metrics

### Performance Metrics
| Metric | Description | Threshold | Alert |
|--------|-------------|-----------|-------|
| Latency | Order book update latency | >200ms | WARNING |
| Latency | Order book update latency | >500ms | ALERT |
| Trades/hour | Execution rate | <1 | WARNING |
| Profit/day | Daily P&L | <0 | WARNING |

### Safety Metrics
| Metric | Description | Threshold | Action |
|--------|-------------|-----------|--------|
| Circuit breaker trips | Safety triggers | >3 | INVESTIGATE |
| Consecutive losses | Loss streak | >3 | STOP |
| Drawdown | Max drawdown | >5% | STOP |
| Daily loss | Daily loss limit | >$5k | STOP |

---

## 📁 Log Files

### Main Log
```
Location: /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/orchestrator.log
Format: YYYY-MM-DD HH:MM:SS - LoggerName - LEVEL - Message
```

### Log Levels
- **INFO** - Normal operation (connections, executions)
- **WARNING** - Near-threshold conditions (latency, drawdown)
- **ERROR** - Failed operations (execution, connection)
- **CRITICAL** - Circuit breaker trips, shutdowns

---

## 🔔 Alerting System

### Alert Categories

1. **Latency Alerts**
   - WARNING: Latency > 200ms
   - ALERT: Latency > 500ms
   - ACTION: Check network, reduce order book depth

2. **Profitability Alerts**
   - WARNING: trades/hour < 1
   - WARNING: Net spread < 0.5%
   - ACTION: Review arbitrage parameters

3. **Safety Alerts**
   - ALERT: Circuit breaker triggered
   - ALERT: Consecutive losses > 3
   - ACTION: Emergency stop, investigate cause

4. **Financial Alerts**
   - WARNING: Daily loss > $2k
   - ALERT: Daily loss > $5k
   - ACTION: Stop trading, review positions

---

## 🛠️ Monitoring Commands

### View Real-time Logs
```bash
tail -f /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/orchestrator.log
```

### Check System Status
```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system
python3 -c "
import json
from pathlib import Path

# Get orchestrator metrics
metrics_file = Path('/tmp/arbitrage_metrics.json')
if metrics_file.exists():
    with open(metrics_file) as f:
        metrics = json.load(f)
    print('Current Metrics:')
    for k, v in metrics.items():
        print(f'  {k}: {v}')
else:
    print('No metrics file found. Run the orchestrator first.')
"
```

### Monitor Circuit Breaker
```bash
grep -i "circuit breaker" /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/orchestrator.log
```

### Monitor Profitability
```bash
grep -i "profit" /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/orchestrator.log
```

---

## 📈 Dashboard

### Metrics to Track

1. **Uptime**
   - Track system availability
   - Alert on unexpected shutdowns

2. **Throughput**
   - Messages processed/minute
   - Opportunities detected/minute
   - Trades executed/minute

3. **Profitability**
   - Net profit per trade
   - Daily P&L
   - Win rate

4. **Risk**
   - Current exposure
   - Open positions
   - Drawdown

---

## 🚨 Emergency Procedures

### Circuit Breaker Triggered
1. Check logs for trigger reason
2. Assess current positions
3. Decide: Resume or investigate further

### High Loss Detected
1. Stop trading immediately
2. Review recent trades
3. Check for datafeed issues
4. Investigate arbitrage parameters

### Connection Issues
1. Check network connectivity
2. Verify API endpoint status
3. Check rate limits
4. Restart clients if needed

---

## 📋 Regular Maintenance

### Daily
- [ ] Check daily P&L
- [ ] Review circuit breaker trips
- [ ] Monitor latency trends

### Weekly
- [ ] Analyze trade patterns
- [ ] Review profitability metrics
- [ ] Update arbitrage parameters if needed
- [ ] Clean up old logs

### Monthly
- [ ] Full performance review
- [ ] System capacity planning
- [ ] Security audit
- [ ] Backup configuration

---

## 🔒 Security

### Environment Variables
```bash
export POLYMARKET_API_KEY="your_key"
export POLYMARKET_SECRET="your_secret"
export KALSHI_API_KEY="your_key"
export KALSHI_SECRET="your_secret"
```

### Connection Security
- Use HTTPS for all API calls
- Implement rate limiting
- Monitor for unusual patterns
- Enable 2FA on exchange accounts

---

## 📞 Support

### Monitoring Setup Issues
- Check logging configuration
- Verify file permissions
- Ensure disk space available

### Alert False Positives
- Adjust thresholds in config.json
- Review alerting rules
- Check for known issues

### System Downtime
- Check orchestrator logs
- Verify WebSocket connections
- Review circuit breaker state

---

**Monitoring Guide v2.0 - 2026-04-14**

*Setup complete. System ready for production monitoring.*
