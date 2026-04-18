import json
import time
from typing import Dict, List, Any
from pathlib import Path

def fetch_all_markets(
    kalshi_config: Dict[str, Any],
    polymarket_config: Dict[str, Any],
    strategy_config: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Baseline market fetcher.
    
    Current approach:
    - Sequential requests
    - Fixed retries
    - No caching
    - No fallback strategies
    
    Known issues:
    - Slow (no parallelization)
    - Fails completely on API errors
    - No smart rate limiting
    - Wastes time on low-value markets
    """
    results = {
        "kalshi_markets": [],
        "polymarket_markets": [],
        "fetch_time_ms": 0,
        "success_rate": 0.0,
        "cache_hits": 0,
        "api_calls": 0,
        "errors": []
    }
    
    start_time = time.time() * 1000
    
    # Fetch Kalshi
    try:
        # Simulate API call
        import urllib.request
        import ssl
        
        ssl_context = ssl._create_unverified_context()
        headers = {
            'Authorization': f"Bearer {kalshi_config.get('api_key', '')}",
            'Content-Type': 'application/json'
        }
        
        req = urllib.request.Request(
            f"{kalshi_config.get('base_url', '')}/markets",
            headers=headers,
            method='GET'
        )
        
        with urllib.request.urlopen(req, context=ssl_context, timeout=kalshi_config.get('timeout', 30)) as response:
            data = json.loads(response.read().decode('utf-8'))
            results["kalshi_markets"] = data.get("markets", [])
            results["api_calls"] += 1
            
    except Exception as e:
        results["errors"].append(f"Kalshi fetch failed: {str(e)}")
    
    # Fetch Polymarket
    try:
        # Try REST API
        import urllib.request
        import ssl
        
        ssl_context = ssl._create_unverified_context()
        headers = {
            'Accept': 'application/json'
        }
        
        req = urllib.request.Request(
            f"{polymarket_config.get('base_url', '')}/markets",
            headers=headers,
        )
        
        with urllib.request.urlopen(req, context=ssl_context, timeout=polymarket_config.get('timeout', 30)) as response:
            data = json.loads(response.read().decode('utf-8'))
            results["polymarket_markets"] = data.get("markets", [])
            results["api_calls"] += 1
            
    except Exception as e:
        # No fallback - just fail
        # Try CSV fallback
                try:
                    csv_path = Path("poly_data/markets.csv")
                    if csv_path.exists():
                        import csv
                        with open(csv_path) as f:
                            reader = csv.DictReader(f)
                            pm_markets = []
                            for row in list(reader)[:100]:
                                pm_markets.append({
                                    "id": row.get("id", ""),
                                    "question": row.get("question", ""),
                                    "active": row.get("active", "true").lower() == "true",
                                    "outcomes": [{"name": "Yes", "price": 0.5}],
                                    "volume": row.get("volume", "0")
                                })
                            results["polymarket_markets"] = pm_markets
                            results["cache_hits"] += 1
                    else:
                        results["errors"].append(f"Polymarket fetch failed: {str(e)}")
                except Exception as e2:
                    results["errors"].append(f"Polymarket fetch failed: {str(e)}, CSV fallback failed: {str(e2)}")
    
    end_time = time.time() * 1000
    results["fetch_time_ms"] = int(end_time - start_time)
    
    # Calculate success rate
    total_attempted = 2  # Kalshi + Polymarket
    total_succeeded = (1 if results["kalshi_markets"] else 0) + (1 if results["polymarket_markets"] else 0)
    results["success_rate"] = total_succeeded / total_attempted if total_attempted > 0 else 0
    
    return results
