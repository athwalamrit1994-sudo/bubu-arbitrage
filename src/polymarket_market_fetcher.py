#!/usr/bin/env python3
"""
Polymarket Market Fetcher

Fetches Polymarket markets from pre-fetched CSV data.
Reuses the poly_data/ markets.csv file that was already downloaded and processed.
"""

import os
import sys
import csv
import json
from datetime import datetime, timezone
from typing import List, Dict, Optional


def fetch_polymarket_markets(limit: int = 100, offset: int = 0, fetch_prices: bool = True) -> List[Dict]:
    """
    Fetch Polymarket markets from CSV file or live API.
    
    Args:
        limit: Maximum number of markets to return
        offset: Offset for pagination
        fetch_prices: Whether to fetch current prices from API
        
    Returns:
        List of market dictionaries with normalized fields
    """
    # Path to poly_data markets.csv (cloned earlier)
    csv_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        '..', 'poly_data', 'markets.csv'
    )
    
    if not os.path.exists(csv_path):
        print(f"Error: Polymarket markets CSV not found at {csv_path}")
        print("Please run poly_data/update_markets.py first to generate the file")
        return []
    
    markets = []
    
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            # Skip to offset
            for _ in range(offset):
                next(reader, None)
            
            # Read up to limit markets
            for i, row in enumerate(reader):
                if i >= limit:
                    break
                
                # Normalize fields
                market = {
                    'id': row.get('id', ''),
                    'question': row.get('question', ''),
                    'answer1': row.get('answer1', ''),
                    'answer2': row.get('answer2', ''),
                    'neg_risk': row.get('neg_risk', 'False').lower() == 'true',
                    'market_slug': row.get('market_slug', ''),
                    'token1': row.get('token1', ''),
                    'token2': row.get('token2', ''),
                    'condition_id': row.get('condition_id', ''),
                    'volume': row.get('volume', '0'),
                    'ticker': row.get('ticker', ''),
                    'closedTime': row.get('closedTime', ''),
                    'createdAt': row.get('createdAt', ''),
                    # Initialize price fields
                    'yes_price': None,
                    'no_price': None
                }
                
                markets.append(market)
        
        # If fetch_prices is enabled, try to get current prices
        if fetch_prices:
            fetch_polymarket_prices(markets)
        
        return markets
        
    except Exception as e:
        print(f"Error reading Polymarket markets CSV: {e}")
        return []


def fetch_active_polymarket_markets(limit: int = 100) -> List[Dict]:
    """
    Fetch only active (non-closed) Polymarket markets.
    
    Args:
        limit: Maximum number of markets to return
        
    Returns:
        List of active market dictionaries
    """
    all_markets = fetch_polymarket_markets(limit=limit*2)  # Get extra to filter
    
    # Filter out closed markets
    active = []
    for market in all_markets:
        closed_time = market.get('closedTime', '')
        if not closed_time or closed_time == '':
            active.append(market)
    
    return active[:limit]


def get_polymarket_market_by_id(market_id: str) -> Optional[Dict]:
    """
    Get a specific Polymarket market by ID.
    
    Args:
        market_id: The market ID to lookup
        
    Returns:
        Market dictionary or None if not found
    """
    markets = fetch_polymarket_markets(limit=10000)  # Get enough to find it
    
    for market in markets:
        if market.get('id') == market_id:
            return market
    
    return None


def get_polymarket_markets_by_search(search_term: str, limit: int = 10) -> List[Dict]:
    """
    Search Polymarket markets by question text.
    
    Args:
        search_term: Text to search for in market questions
        limit: Maximum number of results to return
        
    Returns:
        List of matching market dictionaries
    """
    all_markets = fetch_polymarket_markets(limit=10000)
    
    search_lower = search_term.lower()
    
    matches = []
    for market in all_markets:
        question = market.get('question', '').lower()
        if search_lower in question:
            matches.append(market)
    
    return matches[:limit]


def fetch_polymarket_prices(markets: List[Dict]) -> List[Dict]:
    """
    Fetch current prices for Polymarket markets.
    Uses the gamma-api endpoint to get prices.
    """
    import urllib.request
    import ssl
    import json
    
    # SSL context for Polymarket API
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    
    # Polymarket gamma API
    base_url = 'https://gamma-api.polymarket.com/markets'
    
    for market in markets:
        market_id = market['id']
        ticker = market.get('ticker', market_id)
        
        try:
            # Try to fetch prices for this market
            params = {
                'clob_token_ids': ticker if ticker else market_id
            }
            
            url = f'{base_url}?clob_token_ids={ticker if ticker else market_id}'
            req = urllib.request.Request(url)
            
            with urllib.request.urlopen(req, context=ssl_context, timeout=10) as response:
                data = json.loads(response.read().decode())
                poly_markets = data.get('markets', [])
                
                if poly_markets and len(poly_markets) > 0:
                    pm = poly_markets[0]
                    # Try to extract prices from outcomes
                    outcomes = pm.get('outcomes', {})
                    if outcomes:
                        for outcome_id, outcome_data in outcomes.items():
                            price = outcome_data.get('price', {})
                            if outcome_id == '0':  # YES outcome
                                market['yes_price'] = float(price.get('min', 0))
                            elif outcome_id == '1':  # NO outcome
                                market['no_price'] = float(price.get('min', 0))
        
        except Exception as e:
            # Prices not available for this market, use defaults
            pass
    
    return markets


def fetch_polymarket_trades(market_id: str, limit: int = 100) -> List[Dict]:
    """
    Fetch trades for a specific Polymarket.
    
    Args:
        market_id: The Polymarket ID
        limit: Maximum number of trades to return
        
    Returns:
        List of trade dictionaries
    """
    # Trades are stored in processed/trades.csv
    trades_csv_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        '..', 'poly_data', 'processed', 'trades.csv'
    )
    
    if not os.path.exists(trades_csv_path):
        print(f"Error: Trades CSV not found at {trades_csv_path}")
        return []
    
    trades = []
    
    try:
        with open(trades_csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                if row.get('market_id') == market_id:
                    trade = {
                        'timestamp': row.get('timestamp', ''),
                        'market_id': row.get('market_id', ''),
                        'maker': row.get('maker', ''),
                        'taker': row.get('taker', ''),
                        'maker_direction': row.get('maker_direction', ''),
                        'taker_direction': row.get('taker_direction', ''),
                        'price': row.get('price', ''),
                        'usd_amount': row.get('usd_amount', ''),
                        'token_amount': row.get('token_amount', ''),
                        'transactionHash': row.get('transactionHash', '')
                    }
                    trades.append(trade)
                    
                    if len(trades) >= limit:
                        break
        
        return trades
        
    except Exception as e:
        print(f"Error reading Polymarket trades CSV: {e}")
        return []


def main():
    """Test function for Polymarket market fetcher."""
    print("="*60)
    print("POLYMARKET MARKET FETCHER TEST")
    print("="*60)
    print()
    
    # Test 1: Fetch limited markets
    print("Test 1: Fetching 5 markets...")
    markets = fetch_polymarket_markets(limit=5)
    print(f"  Fetched {len(markets)} markets")
    
    if markets:
        print("\n  First market:")
        print(f"    ID: {markets[0]['id'][:20]}...")
        print(f"    Question: {markets[0]['question'][:60]}...")
        print()
    
    # Test 2: Fetch active markets
    print("Test 2: Fetching active markets...")
    active = fetch_active_polymarket_markets(limit=5)
    print(f"  Found {len(active)} active markets")
    print()
    
    # Test 3: Search markets
    print("Test 3: Searching for 'GTA VI'...")
    search_results = get_polymarket_markets_by_search("GTA VI", limit=3)
    print(f"  Found {len(search_results)} matching markets")
    if search_results:
        print(f"    First match: {search_results[0]['question'][:60]}...")
    print()
    
    # Test 4: Get trades
    print("Test 4: Fetching trades for a market...")
    if markets:
        trades = fetch_polymarket_trades(markets[0]['id'], limit=3)
        print(f"  Found {len(trades)} trades for market {markets[0]['id'][:20]}...")
    print()
    
    print("="*60)
    print("TESTS COMPLETE")
    print("="*60)


if __name__ == "__main__":
    main()
