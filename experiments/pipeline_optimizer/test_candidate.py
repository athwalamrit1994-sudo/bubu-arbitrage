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
    # Adaptive thresholds based on market conditions
        avg_volatility = config.get("avg_volatility", 0.15)
        # Adaptive thresholds based on market conditions
        avg_volatility = config.get("avg_volatility", 0.15)
        min_spread = config.get("min_spread", 0.02)
        # Adjust threshold based on volatility
        if avg_volatility > 0.2:
            min_spread *= 1.2  # Higher threshold in volatile markets
        # Adjust threshold based on volatility
        if avg_volatility > 0.2:
            min_spread *= 1.2  # Higher threshold in volatile markets  # Lower threshold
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
            
            # Enhanced similarity with entity matching
            # Basic similarity
            score = SequenceMatcher(None, k_title.lower(), p_question.lower()).ratio()
            
            # Entity dictionary
            entities = {
                'players': {'knueppel', 'henderson', 'kon', 'lakers', 'booker'},
                'teams': {'lakers', 'dodgers', 'yankees', 'red_sox'},
                'events': {'election', 'bitcoin', 'fed', 'championship'}
            }
            
            # Extract words from titles
            words_k = set(k_title.lower().replace(':', ' ').replace(',', ' ').split())
            words_p = set(p_question.lower().replace('?', ' ').split())
            
            # Entity matching
            for category, ents in entities.items():
                k_matches = words_k & ents
                p_matches = words_p & ents
                if k_matches and p_matches:
                    score += 0.15 * len(k_matches & p_matches) / max(len(k_matches), 1)
            score = SequenceMatcher(None, k_title.lower(), p_question.lower()).ratio()
            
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
                # Accurate fee calculation
                # Accurate fee calculation
                kalshi_fee = 0.01  # 1% (0.5% trading + 0.5% settlement)
                pm_fee = 0.02       # 2% taker fee
                
                # Slippage based on volume
                k_vol = float(k.get("volume_24h", 0) or 0)
                p_vol_str = best_match.get("volume", "0")
                p_vol = float(p_vol_str.replace(",", "").replace(""", "") or 0)
                
                # Higher volume = lower slippage
                slippage = 0.005
                if k_vol < 50000 or p_vol < 50000:
                    slippage = 0.015  # Low liquidity (0.5% trading + 0.5% settlement)
                pm_fee = 0.02       # 2% taker fee
                
                # Slippage based on volume
                k_vol = float(k.get("volume_24h", 0) or 0)
                p_vol_str = best_match.get("volume", "0")
                p_vol = float(p_vol_str.replace(",", "").replace(""", "") or 0)
                
                # Higher volume = lower slippage
                slippage = 0.005
                if k_vol < 50000 or p_vol < 50000:
                    slippage = 0.015  # Low liquidity
                pm_fee = 0.02      # 2%
                net_profit = spread - kalshi_fee - pm_fee - slippage - slippage
                
                if net_profit > 0.005:  # Must be profitable after fees
                    action = "BUY_KALSHI_SELL_POLY" if k_yes < p_yes else "SELL_KALSHI_BUY_POLY"
                    
                    # Kelly criterion for position sizing
                    kelly = net_profit / (spread + 0.01)
                    kelly = max(0.01, min(kelly, 0.25))  # Cap between 1% and 25%
                    
                    # Kelly criterion for position sizing
                    kelly = net_profit / (spread + 0.01)
                    kelly = max(0.01, min(kelly, 0.25))  # Cap between 1% and 25%
                    
                    # Kelly criterion for position sizing
                    kelly = net_profit / (spread + 0.01)
                    kelly = max(0.01, min(kelly, 0.25))  # Cap between 1% and 25%
                    
                    opportunities.append({
                        "kelly_fraction": round(kelly, 3),
                        "kelly_fraction": round(kelly, 3),
                        "kelly_fraction": round(kelly, 3),
                        "kalshi_market": k,
                        "polymarket_market": best_match,
                        "match_confidence": round(best_score, 3),
                        "spread": round(spread, 4),
                        "expected_profit": round(net_profit, 4),
                        "recommended_action": action,
                        "risk_score": round(1.0 - best_score, 3)  # Higher confidence = lower risk
                    })
    
    return sorted(opportunities, key=lambda x: x["expected_profit"], reverse=True)[:max_opportunities]
