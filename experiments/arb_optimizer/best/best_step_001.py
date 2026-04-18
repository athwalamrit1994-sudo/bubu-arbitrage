import json
from typing import List, Dict, Any, Optional
from difflib import SequenceMatcher

def find_arbitrage(
    kalshi_markets: List[Dict[str, Any]], 
    polymarket_markets: List[Dict[str, Any]],
    config: Optional[Dict] = None
) -> List[Dict[str, Any]]:
    """
    WORKING arbitrage detection - fixed baseline.
    """
    config = config or {}
    min_spread = config.get("min_spread", 0.02)  # Lower threshold
    min_similarity = config.get("min_similarity", 0.4)  # Lower for better recall
    max_opportunities = config.get("max_opportunities", 20)
    
    opportunities = []
    
    for k in kalshi_markets:
        # Check if active
        if k.get("status") != "active":
            continue
            
        k_title = k.get("title", "")
        k_yes = float(k.get("yes_ask_dollars", 0) or 0)
        
        if k_yes <= 0.01 or k_yes >= 0.99:
            continue
        
        best_match = None
        best_score = 0
        
        for p in polymarket_markets:
            if not p.get("active", True):
                continue
                
            p_question = p.get("question", "")
            
            # Calculate similarity
            score = SequenceMatcher(None, k_title.lower(), p_question.lower()).ratio()
            
            if score > best_score:
                best_score = score
                best_match = p
        
        if best_match and best_score >= min_similarity:
            # Get PM YES price - support both old format (outcomes list of dicts) and new format (direct fields)
            p_yes = best_match.get("yes_ask_dollars") or best_match.get("yes_bid_dollars")
            
            if p_yes is None:
                # Fallback to outcomes parsing for backward compatibility
                for outcome in best_match.get("outcomes", []):
                    if isinstance(outcome, dict) and outcome.get("name", "").lower() == "yes":
                        p_yes = float(outcome.get("price", 0))
                        break
            
            if p_yes is None:
                continue
            
            spread = abs(p_yes - k_yes)
            
            if spread >= min_spread:
                # Calculate net profit with actual fees
                kalshi_fee = 0.01  # 1%
                pm_fee = 0.02      # 2%
                net_profit = spread - kalshi_fee - pm_fee
                
                if net_profit > 0.005:  # Must be profitable after fees
                    action = "BUY_KALSHI_SELL_POLY" if k_yes < p_yes else "SELL_KALSHI_BUY_POLY"
                    
                    opportunities.append({
                        "kalshi_market": k,
                        "polymarket_market": best_match,
                        "match_confidence": round(best_score, 3),
                        "spread": round(spread, 4),
                        "expected_profit": round(net_profit, 4),
                        "recommended_action": action,
                        "risk_score": round(1.0 - best_score, 3)  # Higher confidence = lower risk
                    })
    
    return sorted(opportunities, key=lambda x: x["expected_profit"], reverse=True)[:max_opportunities]
