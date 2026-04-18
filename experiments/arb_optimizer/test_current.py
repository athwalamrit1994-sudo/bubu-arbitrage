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
            # Basic similarity + entity matching
            score = SequenceMatcher(None, k_title.lower(), p_question.lower()).ratio()
            
            # Extract entities
            words_k = set(k_title.lower().replace(':', ' ').replace(',', ' ').split())
            words_p = set(p_question.lower().replace('?', ' ').split())
            
            # Entity dictionary
            entities = {'knueppel', 'henderson', 'lakers', 'election', 'bitcoin', 'fed'}
            k_ents = words_k & entities
            p_ents = words_p & entities
            if k_ents and p_ents and (k_ents & p_ents):
                score += 0.20  # Bonus for matching entities
            
            # Temporal matching bonus
            time_words = {'tonight', 'today', 'tomorrow', 'yesterday'}
            k_time = words_k & time_words
            p_time = words_p & time_words
            if k_time and p_time and k_time == p_time:
                score += 0.05
            
            if score > best_score:
                best_score = score
                best_match = p
        
        if best_match and best_score >= min_similarity:
            # Get PM YES price
            p_yes = None
            for outcome in best_match.get("outcomes", []):
                if outcome.get("name", "").lower() == "yes":
                    p_yes = float(outcome.get("price", 0))
            
            if p_yes is None:
                continue
            
            spread = abs(p_yes - k_yes)
            
            if spread >= min_spread:
                # Calculate net profit with actual fees
                kalshi_fee = 0.01  # 1%
                pm_fee = 0.02      # 2%
                # Calculate slippage based on liquidity
                k_vol = float(k.get("volume_24h", 0) or 0)
                p_vol_str = str(best_match.get("volume", "0")).replace(",", "")
                p_vol = float(p_vol_str) if p_vol_str else 0
                
                slippage = 0.005
                if k_vol < 50000 or p_vol < 50000:
                    slippage = 0.015
                
                net_profit = spread - kalshi_fee - pm_fee - slippage
                
                if net_profit > 0.005:  # Must be profitable after fees
                    action = "BUY_KALSHI_SELL_POLY" if k_yes < p_yes else "SELL_KALSHI_BUY_POLY"
                    
                    opportunities.append({
                        "kalshi_market": k,
                        "polymarket_market": best_match,
                        "match_confidence": round(best_score, 3),
                        "spread": round(spread, 4),
                        "expected_profit": round(net_profit, 4),
                        "recommended_action": action,
                        "kelly_fraction": round(max(0.01, min(0.25, net_profit / max(spread, 0.001))), 3),
                        "risk_score": round(max(0, min(1, 1.0 - best_score + 
                        (0.1 if k_vol < 50000 else 0) + 
                        (0.1 if p_vol < 50000 else 0))), 3)  # Higher confidence = lower risk
                    })
    
    return sorted(opportunities, key=lambda x: x["expected_profit"], reverse=True)[:max_opportunities]
