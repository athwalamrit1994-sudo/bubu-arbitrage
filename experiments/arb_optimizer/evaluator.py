#!/usr/bin/env python3
"""
Evaluator for arbitrage optimizer.
Tests the candidate function on historical data.
"""

import json
import sys
import importlib.util
from pathlib import Path

# Test data - synthetic but representative
def load_test_data():
    """Load synthetic test data with known opportunities."""
    return {
        "kalshi_markets": [
            {
                "ticker": "KX-001",
                "title": "yes Lakers win tonight",
                "yes_ask_dollars": 0.65,
                "no_bid_dollars": 0.35,
                "volume_24h": 100000,
                "status": "active"
            },
            {
                "ticker": "KX-002",
                "title": "yes Election result announced today",
                "yes_ask_dollars": 0.72,
                "no_bid_dollars": 0.28,
                "volume_24h": 500000,
                "status": "active"
            },
            {
                "ticker": "KX-003",
                "title": "yes Bitcoin over 100k by month end",
                "yes_ask_dollars": 0.25,
                "no_bid_dollars": 0.75,
                "volume_24h": 200000,
                "status": "active"
            },
            {
                "ticker": "KX-004",
                "title": "yes Fed raises rates this quarter",
                "yes_ask_dollars": 0.48,
                "no_bid_dollars": 0.52,
                "volume_24h": 300000,
                "status": "active"
            },
            {
                "ticker": "KX-005",
                "title": "yes Knueppel scores 2+ tonight",
                "yes_ask_dollars": 0.55,
                "no_bid_dollars": 0.45,
                "volume_24h": 50000,
                "status": "active"
            }
        ],
        "polymarket_markets": [
            {
                "id": "pm-001",
                "question": "Lakers to win tonight?",
                "slug": "lakers-tonight",
                "outcomes": [{"name": "Yes", "price": 0.58}, {"name": "No", "price": 0.42}],
                "volume": "120000",
                "active": True
            },
            {
                "id": "pm-002",
                "question": "Election results announced today?",
                "slug": "election-today",
                "outcomes": [{"name": "Yes", "price": 0.65}, {"name": "No", "price": 0.35}],
                "volume": "600000",
                "active": True
            },
            {
                "id": "pm-003",
                "question": "Bitcoin over $100k by end of month?",
                "slug": "bitcoin-100k",
                "outcomes": [{"name": "Yes", "price": 0.22}, {"name": "No", "price": 0.78}],
                "volume": "250000",
                "active": True
            },
            {
                "id": "pm-004",
                "question": "Fed to raise rates this quarter?",
                "slug": "fed-raise",
                "outcomes": [{"name": "Yes", "price": 0.45}, {"name": "No", "price": 0.55}],
                "volume": "350000",
                "active": True
            },
            {
                "id": "pm-005",
                "question": "Kon Knueppel scores 2+ tonight?",
                "slug": "knueppel-2",
                "outcomes": [{"name": "Yes", "price": 0.48}, {"name": "No", "price": 0.52}],
                "volume": "60000",
                "active": True
            },
            {
                "id": "pm-006",
                "question": "Irrelevant market not matching",
                "slug": "irrelevant",
                "outcomes": [{"name": "Yes", "price": 0.5}, {"name": "No", "price": 0.5}],
                "volume": "1000",
                "active": True
            }
        ],
        "ground_truth": {
            "valid_opportunities": [
                {"k_ticker": "KX-001", "pm_id": "pm-001", "expected_profit": 0.05},  # Lakers
                {"k_ticker": "KX-002", "pm_id": "pm-002", "expected_profit": 0.07},  # Election
                {"k_ticker": "KX-003", "pm_id": "pm-003", "expected_profit": 0.03},  # Bitcoin
                {"k_ticker": "KX-004", "pm_id": "pm-004", "expected_profit": 0.03},  # Fed
                {"k_ticker": "KX-005", "pm_id": "pm-005", "expected_profit": 0.07},  # Knueppel
            ]
        }
    }


def evaluate(candidate_path: str) -> dict:
    """Evaluate candidate arbitrage function."""
    
    # Load candidate
    candidate_file = Path(candidate_path)
    if not candidate_file.exists():
        # Try with .py extension
        candidate_file = Path(candidate_path + ".py")
        if not candidate_file.exists():
            return {"error": f"File not found: {candidate_path}"}
    
    spec = importlib.util.spec_from_file_location("candidate", str(candidate_file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    find_arbitrage = mod.find_arbitrage
    
    # Load test data
    data = load_test_data()
    
    # Run candidate
    import time
    start = time.time()
    opportunities = find_arbitrage(
        data["kalshi_markets"],
        data["polymarket_markets"],
        {}  # Default config
    )
    elapsed = time.time() - start
    
    # Score
    total_profit = 0.0
    false_positives = 0
    missed_opportunities = 0
    found_valid = []
    
    gt = data["ground_truth"]["valid_opportunities"]
    gt_set = {(o["k_ticker"], o["pm_id"]) for o in gt}
    
    for opp in opportunities:
        k_ticker = opp.get("kalshi_market", {}).get("ticker")
        pm_id = opp.get("polymarket_market", {}).get("id")
        is_valid = (k_ticker, pm_id) in gt_set
        
        if is_valid:
            total_profit += opp.get("expected_profit", 0)
            found_valid.append((k_ticker, pm_id))
        else:
            false_positives += 1
    
    # Check missed
    for gt_opp in gt:
        if (gt_opp["k_ticker"], gt_opp["pm_id"]) not in found_valid:
            missed_opportunities += 1
    
    # Calculate score
    score = total_profit - (false_positives * 0.5) - (missed_opportunities * 0.3)
    
    # Speed penalty if too slow
    speed_penalty = max(0, elapsed - 1.0) * 0.1
    score -= speed_penalty
    
    return {
        "score": round(score, 3),
        "total_profit": round(total_profit, 3),
        "false_positives": false_positives,
        "missed_opportunities": missed_opportunities,
        "opportunities_found": len(opportunities),
        "valid_found": len(found_valid),
        "runtime_ms": round(elapsed * 1000, 1)
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python evaluator.py <path_to_candidate>")
        sys.exit(1)
    
    result = evaluate(sys.argv[1])
    print(json.dumps(result))
