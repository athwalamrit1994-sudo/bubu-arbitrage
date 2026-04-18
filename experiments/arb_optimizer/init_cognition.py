#!/usr/bin/env python3
"""
Initialize cognition store for arbitrage optimizer.
"""

import sys
from pathlib import Path

# Add ASI-Evolve to path
sys.path.insert(0, '/tmp/ASI-Evolve')

from cognition.store import CognitionStore

def init_cognition():
    store = CognitionStore(storage_dir="experiments/arb_optimizer/cognition_data")
    
    # Domain knowledge about prediction market arbitrage
    store.add([
        {
            "title": "Prediction Market Arbitrage",
            "content": "Arbitrage in prediction markets exploits price differences between exchanges for the same event. Key factors: (1) same outcome must be priced differently, (2) both markets must settle to the same result, (3) fees must not exceed profit, (4) liquidity sufficient to fill orders.",
            "tags": ["arbitrage", "basics", "pm"]
        },
        {
            "title": "Kalshi Market Structure",
            "content": "Kalshi markets are binary (Yes/No) contracts priced 0.01-0.99 dollars. Fees: 0.5% trading + 0.5% settlement = 1% total. Markets have tickers like KXMVECHALLENGE. Settlement is fast (hours after event conclusion).",
            "tags": ["kalshi", "fees", "structure"]
        },
        {
            "title": "Polymarket Market Structure",
            "content": "Polymarket uses conditional tokens representing outcome probabilities (0-1). Fees: 2% taker fee on each trade. Markets have numeric IDs and descriptive slugs. Settlement can take days after event. Liquidity varies significantly.",
            "tags": ["polymarket", "fees", "structure"]
        },
        {
            "title": "Effective Similarity Matching",
            "content": "Beyond string similarity, consider: (1) Named entity extraction (player names, teams), (2) Temporal matching (date/time), (3) Outcome direction (both YES vs both NO), (4) Semantic similarity via embeddings, (5) Cosine similarity on TF-IDF vectors.",
            "tags": ["matching", "similarity", "nlp"]
        },
        {
            "title": "Transaction Cost Model",
            "content": "Net profit = gross_spread - kalshi_fees - polymarket_fees - slippage - opportunity_cost. Kalshi: ~1%, Polymarket: ~2%, slippage varies 0.1-1% by liquidity. Break-even spread = ~3.5%. Profitable requires >5% gross spread typically.",
            "tags": ["fees", "profit", "model"]
        },
        {
            "title": "Smart Matching Strategies",
            "content": "Best matching: (1) Extract entities via NER, (2) Match temporal expressions, (3) Check outcome equivalence, (4) Use embedding similarity for paraphrasing, (5) Weight by entity overlap, not just string similarity.",
            "tags": ["matching", "entities", "strategy"]
        },
        {
            "title": "Adaptive Thresholds",
            "content": "Fixed thresholds are suboptimal. Consider: market volatility (higher vol = higher threshold), time to expiration (less time = lower spread acceptable), historical success rate per pattern, portfolio risk limits.",
            "tags": ["thresholds", "adaptive", "risk"]
        },
        {
            "title": "Risk-Adjusted Position Sizing",
            "content": "Position size should scale with: match confidence, expected profit, inverse risk score, available liquidity. Kelly criterion: f = (bp - q) / b where b=odds, p=win_prob, q=loss_prob.",
            "tags": ["position_sizing", "kelly", "risk"]
        },
        {
            "title": "False Positive Reduction",
            "content": "Reduce false positives by: (1) Requiring exact entity match, (2) Checking settlement timing aligns, (3) Volume filtering (min $10k volume), (4) Historical pattern validation, (5) Cross-validation with manual ground truth.",
            "tags": ["false_positives", "validation", "filtering"]
        },
        {
            "title": "Liquidity Considerations",
            "content": "Low liquidity markets have high slippage. Filter: Kalshi volume >$10k, Polymarket volume >$50k. Large orders (>$1000) impact price significantly. Consider order book depth, not just displayed price.",
            "tags": ["liquidity", "volume", "slippage"]
        }
    ])
    
    print("✅ Cognition store initialized with arbitrage domain knowledge")

if __name__ == "__main__":
    init_cognition()
