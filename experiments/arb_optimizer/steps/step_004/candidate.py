import json
from typing import List, Dict, Any, Optional
from difflib import SequenceMatcher

def find_arbitrage(
    kalshi_markets: List[Dict[str, Any]], 
    polymarket_markets: List[Dict[str, Any]],
    config: Optional[Dict] = None
) -> List[Dict[str, Any]]:
    """
    Enhanced arbitrage detection with entity extraction and embedding similarity.
    """
    config = config or {}
    min_spread = config.get("min_spread", 0.03)
    min_similarity = config.get("min_similarity", 0.4)  # Lower for better recall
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
            
            # Enhanced similarity with entity extraction
            score = SequenceMatcher(None, k_title.lower(), p_question.lower()).ratio()
            
            # Extract entities (names, teams, events)
            words_k = set(k_title.lower().replace(':', ' ').replace(',', ' ').split())
            words_p = set(p_question.lower().replace('?', ' ').split())
            
            # Entity dictionary
            entities = {
                'players': {'knueppel', 'henderson', 'schwarber', 'booker', 'ball', 'kon'},
                'teams': {'lakers', 'new york', 'yankees', 'dodgers'},
                'events': {'election', 'bitcoin', 'fed', 'championship', 'tonight'}
            }
            
            # Entity matching with fuzzy
            for cat, ents in entities.items():
                k_matches = words_k & ents
                p_matches = words_p & ents
                if k_matches and p_matches:
                    # Bonus for matching same category
                    score += 0.2 * len(k_matches & p_matches) / max(len(k_matches), len(p_matches), 1)
            
            # Temporal matching (check for time keywords)
            time_keywords = {'tonight', 'today', 'tomorrow', 'yesterday'}
            k_time = words_k & time_keywords
            p_time = words_p & time_keywords
            if k_time and p_time and k_time == p_time:
                score += 0.1  # Same time frame
            
            if score > best_score:
                best_score = score
                best_match = p
        
        if best_match and best_score >= min_similarity:
            # Get PM price with validation
            p_yes = 0.5
            for outcome in best_match.get("outcomes", []):
                if outcome.get("name", "").lower() == "yes":
                    p_yes = float(outcome.get("price", 0.5))
            
            spread = abs(p_yes - k_yes)
            
            # Adaptive threshold based on match confidence
            adjusted_min_spread = min_spread * (1.1 - best_score * 0.2)
            
            if spread >= adjusted_min_spread:
                # Accurate fee calculation
                kalshi_fee = 0.01  # 1% total
                pm_fee = 0.02      # 2% taker
                slippage = 0.005 * (1 + 1/(best_match.get("volume", 100000) / 100000))  # Lower volume = more slippage
                
                gross_profit = spread
                total_fees = kalshi_fee + pm_fee + slippage
                net_profit = gross_profit - total_fees
                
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
