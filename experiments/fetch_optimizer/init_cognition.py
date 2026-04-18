#!/usr/bin/env python3
"""
Initialize cognition store for fetch optimizer.
"""

import sys
from pathlib import Path

sys.path.insert(0, '/tmp/ASI-Evolve')

from cognition.store import CognitionStore

def init_cognition():
    store = CognitionStore(storage_dir="experiments/fetch_optimizer/cognition_data")
    
    store.add([
        {
            "title": "Multi-Strategy Fallback",
            "content": "Reliable fetching requires multiple strategies: (1) Official REST API (fastest), (2) Public endpoints (if available), (3) CSV snapshots (reliable fallback), (4) WebSocket streams (real-time), (5) Cached data (stale but available). Try each in order until success.",
            "tags": ["fallback", "reliability", "strategy"]
        },
        {
            "title": "Kalshi API Behavior",
            "content": "Kalshi API is reliable but rate-limited (~10 req/sec). Returns JSON with markets array. Supports pagination. Requires authentication. Markets endpoint: GET /markets. Rate limit headers: X-RateLimit-Remaining.",
            "tags": ["kalshi", "api", "rate_limit"]
        },
        {
            "title": "Polymarket API Challenges",
            "content": "Polymarket gamma-api often blocked by Cloudflare (403 error). Fallback strategies: (1) Try gamma-api.polymarket.com/events, (2) Use polymarket.com internal endpoints, (3) Parse their GraphQL API, (4) Download CSV snapshot, (5) Use decentralized subgraph.",
            "tags": ["polymarket", "api", "cloudflare", "workaround"]
        },
        {
            "title": "Intelligent Caching",
            "content": "Cache strategy by data freshness needs: Active markets (1 min), Recent closed (1 hour), Metadata/titles (1 day), Historic data (1 week). Use Redis or local disk. Key: exchange_ticker_timestamp. Invalidate on market close.",
            "tags": ["caching", "performance", "strategy"]
        },
        {
            "title": "Parallel Fetching",
            "content": "Fetch both exchanges concurrently for speed. Use ThreadPoolExecutor or asyncio. Batch: request multiple markets per call if API supports. Queue: prioritize active, high-volume markets. Stream: WebSocket for real-time updates.",
            "tags": ["parallel", "performance", "async"]
        },
        {
            "title": "Adaptive Rate Limiting",
            "content": "Start fast, slow down on 429 errors. Exponential backoff: delay = base * 2^attempt + jitter. Different limits per exchange. Track: requests/min, errors/min, success rate. Adjust dynamically.",
            "tags": ["rate_limit", "backoff", "adaptive"]
        },
        {
            "title": "Selective Fetching",
            "content": "Skip markets: closed >7 days ago, volume <$1000, missing critical fields. Prioritize: active status, high volume, recent activity. Use bloom filter to avoid re-fetching unchanged data.",
            "tags": ["filtering", "selective", "efficiency"]
        },
        {
            "title": "Error Recovery Patterns",
            "content": "Handle errors gracefully: 403 (blocked, try fallback), 404 (market not found, remove from set), 429 (rate limited, back off), 500 (server error, retry), Timeout (network issue, retry with longer timeout).",
            "tags": ["errors", "recovery", "resilience"]
        },
        {
            "title": "Circuit Breaker Pattern",
            "content": "If error rate >50% over 1 minute, stop fetching that exchange. Resume after 5 minutes. Prevents hammering failed API and wasting quota on doomed requests.",
            "tags": ["circuit_breaker", "reliability", "pattern"]
        },
        {
            "title": "WebSocket Streaming",
            "content": "For real-time updates, use WebSocket instead of polling. Kalshi: no official WS, use polling. Polymarket: gamma.polymarket.com WebSocket for price updates. Subscribe to market events. Cache aggressively.",
            "tags": ["websocket", "streaming", "realtime"]
        }
    ])
    
    print("✅ Cognition store initialized with fetch optimization knowledge")

if __name__ == "__main__":
    init_cognition()
