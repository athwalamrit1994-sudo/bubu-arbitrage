#!/usr/bin/env python3
"""
Mock Cognition Store for ASI-Evolve experiments.
Works without full ASI-Evolve package installation.
"""

import json
import os
from pathlib import Path

class MockCognitionStore:
    """Simple mock that stores to JSON instead of FAISS."""
    
    def __init__(self, storage_dir: str):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.data_file = self.storage_dir / "cognition.json"
        self.items = []
    
    def add(self, items):
        """Add items to cognition store."""
        self.items.extend(items)
        
        # Save to JSON
        with open(self.data_file, 'w') as f:
            json.dump(self.items, f, indent=2)
        
        print(f"✅ Added {len(items)} items to cognition store")
        print(f"   Saved to: {self.data_file}")
        
        # Also create a simple text version for ASI-Evolve to read
        text_file = self.storage_dir / "cognition.txt"
        with open(text_file, 'w') as f:
            for item in self.items:
                f.write(f"\n{'='*60}\n")
                f.write(f"Title: {item.get('title', 'N/A')}\n")
                f.write(f"Tags: {', '.join(item.get('tags', []))}\n")
                f.write(f"Content:\n{item.get('content', '')}\n")
        
        print(f"   Text version: {text_file}")


def init_arbitrage_cognition():
    """Initialize cognition for arbitrage optimizer."""
    store = MockCognitionStore("experiments/arb_optimizer/cognition_data")
    
    store.add([
        {
            "title": "Prediction Market Arbitrage",
            "content": "Arbitrage exploits price differences for the same event. Key: (1) same outcome priced differently, (2) both settle to same result, (3) fees < profit, (4) sufficient liquidity.",
            "tags": ["arbitrage", "basics", "pm"]
        },
        {
            "title": "Kalshi Fees",
            "content": "Kalshi: 0.5% trading + 0.5% settlement = 1% total. Fast settlement (hours). Prices 0.01-0.99.",
            "tags": ["kalshi", "fees"]
        },
        {
            "title": "Polymarket Fees",
            "content": "Polymarket: 2% taker fee. Can take days to settle. Prices 0-1 (probabilities).",
            "tags": ["polymarket", "fees"]
        },
        {
            "title": "Entity Extraction",
            "content": "Extract named entities (player names, teams, events) for matching. Use NER or keyword lists.",
            "tags": ["matching", "entities"]
        },
        {
            "title": "Fee Model",
            "content": "Net = gross_spread - 1% (Kalshi) - 2% (PM) - slippage. Break-even ~3.5%. Profitable >5%.",
            "tags": ["fees", "profit"]
        },
        {
            "title": "Adaptive Thresholds",
            "content": "Adjust thresholds based on: volatility, time to expiration, historical win rate.",
            "tags": ["thresholds", "adaptive"]
        },
        {
            "title": "Kelly Criterion",
            "content": "Position size: f = (bp - q) / b where b=odds, p=win_prob. Optimal bankroll fraction.",
            "tags": ["position_sizing", "kelly"]
        },
        {
            "title": "False Positive Reduction",
            "content": "Require: exact entity match, aligned settlement timing, min $10k volume.",
            "tags": ["false_positives", "filtering"]
        },
        {
            "title": "Slippage Model",
            "content": "Low liquidity = high slippage. Filter: volume >$50k. Large orders (>1k) impact price.",
            "tags": ["liquidity", "slippage"]
        },
        {
            "title": "Semantic Similarity",
            "content": "Beyond string match: use embeddings, TF-IDF, or transformers for paraphrase detection.",
            "tags": ["matching", "semantic"]
        }
    ])


def init_fetch_cognition():
    """Initialize cognition for fetch optimizer."""
    store = MockCognitionStore("experiments/fetch_optimizer/cognition_data")
    
    store.add([
        {
            "title": "Multi-Strategy Fallback",
            "content": "Try: (1) Official API, (2) Public endpoint, (3) CSV snapshot, (4) WebSocket. Stop on first success.",
            "tags": ["fallback", "reliability"]
        },
        {
            "title": "Kalshi Rate Limits",
            "content": "Kalshi: ~10 req/sec. Use X-RateLimit-Remaining header. Exponential backoff on 429.",
            "tags": ["kalshi", "rate_limit"]
        },
        {
            "title": "Polymarket Workarounds",
            "content": "Cloudflare blocks gamma-api. Try: alternate endpoints, GraphQL, CSV snapshots.",
            "tags": ["polymarket", "workaround"]
        },
        {
            "title": "Smart Caching",
            "content": "TTL: active markets 1 min, recent closed 1 hour, metadata 1 day. Key: exchange_ticker_time.",
            "tags": ["caching", "ttl"]
        },
        {
            "title": "Parallel Fetching",
            "content": "Fetch both exchanges concurrently. Use ThreadPoolExecutor or asyncio.",
            "tags": ["parallel", "performance"]
        },
        {
            "title": "Circuit Breaker",
            "content": "If error rate >50%, pause 5 min. Prevents hammering failed API.",
            "tags": ["circuit_breaker", "reliability"]
        },
        {
            "title": "Selective Fetching",
            "content": "Skip: closed >7 days, volume <$1k. Prioritize: active, high volume.",
            "tags": ["filtering", "selective"]
        },
        {
            "title": "Error Recovery",
            "content": "Handle: 403 (try fallback), 404 (remove from set), 429 (back off), 500 (retry).",
            "tags": ["errors", "recovery"]
        }
    ])


def init_pipeline_cognition():
    """Initialize cognition for pipeline optimizer."""
    store = MockCognitionStore("experiments/pipeline_optimizer/cognition_data")
    
    store.add([
        {
            "title": "End-to-End Optimization",
            "content": "Global optimization beats component optimization. Each step's output is next step's input.",
            "tags": ["pipeline", "global"]
        },
        {
            "title": "Unified Cache",
            "content": "Share across stages: raw data, derived features, results. Invalidate on market close.",
            "tags": ["cache", "shared"]
        },
        {
            "title": "Streaming",
            "content": "Process as data arrives. Early exit on high-value opportunities. Parallel streams.",
            "tags": ["streaming", "performance"]
        },
        {
            "title": "Feedback Loop",
            "content": "Learn from execution: actual vs expected profit → update models. Continuous online learning.",
            "tags": ["learning", "feedback"]
        },
        {
            "title": "Circuit Breakers",
            "content": "drawdown >10% → stop, consecutive_losses >5 → reduce size, api_errors >100 → fallback.",
            "tags": ["circuit_breaker", "safety"]
        },
        {
            "title": "Graceful Degradation",
            "content": "If PM down → Kalshi-only. If risk model fails → conservative defaults.",
            "tags": ["degradation", "continuity"]
        },
        {
            "title": "Latency Minimization",
            "content": "Async I/O, pre-computed tables, avoid serialization, hot path optimization.",
            "tags": ["latency", "performance"]
        },
        {
            "title": "Portfolio Management",
            "content": "Track: exposure per outcome, correlation matrix, capital allocation, max drawdown.",
            "tags": ["portfolio", "management"]
        },
        {
            "title": "Dynamic Strategy",
            "content": "High vol → momentum. Low vol → mean reversion. High liq → large positions.",
            "tags": ["strategy", "dynamic"]
        },
        {
            "title": "Monitoring",
            "content": "Track: latency, error rates, win/loss, Sharpe, drawdown. Alert on anomalies.",
            "tags": ["monitoring", "metrics"]
        },
        {
            "title": "Risk-Aware Execution",
            "content": "Batch orders to reduce fees. Prioritize by profit/risk. Correlation-aware sizing.",
            "tags": ["execution", "risk"]
        },
        {
            "title": "Adaptation",
            "content": "Tune thresholds: more capital → lower threshold, cold streak → higher threshold.",
            "tags": ["adaptive", "thresholds"]
        }
    ])


if __name__ == "__main__":
    import os
    os.chdir('/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system')
    
    print("=" * 60)
    print("Initializing Cognition Stores")
    print("=" * 60)
    
    print("\n1. Arbitrage Optimizer")
    init_arbitrage_cognition()
    
    print("\n2. Fetch Optimizer")
    init_fetch_cognition()
    
    print("\n3. Pipeline Optimizer")
    init_pipeline_cognition()
    
    print("\n" + "=" * 60)
    print("✅ All cognition stores initialized!")
    print("=" * 60)
