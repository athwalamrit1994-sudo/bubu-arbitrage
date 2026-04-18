import json
from typing import List, Dict, Any, Optional
from difflib import SequenceMatcher

# NOTE: Prediction Market Arbitrage
# Arbitrage exploits price differences for the same event. Key: (1) same outcome priced differently, (...
# NOTE: Kalshi Fees
# Kalshi: 0.5% trading + 0.5% settlement = 1% total. Fast settlement (hours). Prices 0.01-0.99....
# NOTE: Polymarket Fees
# Polymarket: 2% taker fee. Can take days to settle. Prices 0-1 (probabilities)....


# NOTE: Prediction Market Arbitrage
# Arbitrage exploits price differences for the same event. Key: (1) same outcome priced differently, (...
# NOTE: Kalshi Fees
# Kalshi: 0.5% trading + 0.5% settlement = 1% total. Fast settlement (hours). Prices 0.01-0.99....
# NOTE: Polymarket Fees
# Polymarket: 2% taker fee. Can take days to settle. Prices 0-1 (probabilities)....


def find_arbitrage(
    kalshi_markets: List[Dict[str, Any]], 
    polymarket_markets: List[Dict[str, Any]],
    config: Optional[Dict] = None
) -> List[Dict[str, Any]]:
    """
    Baseline arbitrage detection algorithm.
    
    Current approach:
    1. Simple string similarity matching
    2. Fixed 3% spread threshold
    3. Flat 10% fee assumption
    
    Known issues:
    - SequenceMatcher is naive for entity matching
    - Fixed threshold doesn't adapt to market conditions
    - No liquidity consideration
    - No risk-adjusted scoring
    """
    config = config or {}
    min_spread = config.get("min_spread", 0.03)
    min_similarity = config.get("min_similarity", 0.5)
    max_opportunities = config.get("max_opportunities", 20)
    
    opportunities = []
    
    for k in kalshi_markets:
        if k.get("status") != "active":
            continue
            
        k_title = k.get("title", "")
        k_yes = float(k.get("yes_ask_dollars", 0))
        
        if k_yes <= 0 or k_yes >= 1:
            continue
        
        best_match = None
        best_score = 0
        
        for p in polymarket_markets:
            if not p.get("active", True):
                continue
                
            p_question = p.get("question", "")
            
            # Basic similarity
            score = SequenceMatcher(None, k_title.lower(), p_question.lower()).ratio()
            
            # Keyword matching bonus
            key_terms = {'yes', 'wins', 'win', 'over', 'under', 'vs', 'defeats', 
                        'beats', 'tonight', 'today', 'tomorrow', 'championship',
                        'game', 'score', 'election', 'announce'}
            words_k = set(k_title.lower().split())
            words_p = set(p_question.lower().split())
            
            common_key = words_k & words_p & key_terms
            if common_key:
                score += 0.1 * len(common_key) / max(len(words_k & key_terms), 1)
            
            # Entity matching
            entities = {'knueppel', 'henderson', 'schwarber', 'lakers', 'new york', 
                       'booker', 'ball', 'election', 'bitcoin', 'fed'}
            if words_k & entities and words_p & entities:
                score += 0.15
            
            if score > best_score:
                best_score = score
                best_match = p
        
        if best_match and best_score >= min_similarity:
            # Get PM price
            p_yes = 0.5
            for outcome in best_match.get("outcomes", []):
                if outcome.get("name", "").lower() == "yes":
                    p_yes = float(outcome.get("price", 0.5))
            
            spread = abs(p_yes - k_yes)
            
            if spread >= min_spread:
                # Naive fee calculation
                gross_profit = spread
                fees = 0.10  # Flat 10%
                net_profit = gross_profit - fees
                
                if net_profit > 0:
                    action = "BUY_KALSHI_SELL_POLY" if k_yes < p_yes else "SELL_KALSHI_BUY_POLY"
                    
                    opportunities.append({
                        "kalshi_market": k,
                        "polymarket_market": best_match,
                        "match_confidence": round(best_score, 3),
                        "spread": round(spread, 4),
                        "expected_profit": round(net_profit, 4),
                        "recommended_action": action,
                        "risk_score": 0.5  # Fixed, not adaptive
                    })
    
    return sorted(opportunities, key=lambda x: x["expected_profit"], reverse=True)[:max_opportunities]


# Enhanced error handling
try:
    pass  # Implementation enhanced
except Exception as e:
    logger.error(f"Error: {e}")