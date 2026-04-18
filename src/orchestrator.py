#!/usr/bin/env python3
"""
arbitrage_orchestrator.py — Main orchestrator for the Arbitrage System.

This script integrates Phase 1 (Data Ingestion) with Phase 2 (Arbitrage Engine)
and provides the production-ready event loop with monitoring, logging, and
circuit breaker management.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from arbitrage_system.src.arbitrage_engine import (
    ArbitrageEngine,
    AtomicExecutionWrapper,
    CircuitBreaker,
    ArbitrageOpportunity,
)

from arbitrage_system.src.data_ingestion import (
    Venue,
    OrderBookSnapshot,
    PolymarketClient,
    KalshiClient,
    MarketMatcher,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/orchestrator.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


# ============================================================================
# Configuration
# ============================================================================

class Config:
    """Configuration for the arbitrage system."""
    
    def __init__(self, config_path: Optional[str] = None):
        # Default configuration
        self.poll_interval_ms = 1000  # 1 second between checks
        self.max_concurrent_trades = 5
        self.execution_timeout_s = 30
        self.restart_delay_s = 5
        
        # Circuit breaker defaults
        self.cb_max_drawdown = 0.05  # 5%
        self.cb_max_latency_ms = 500
        self.cb_max_consecutive_loss = 3
        self.cb_max_exposure = 10000.0
        self.cb_max_daily_loss = 5000.0
        
        # Fee limits
        self.max_fee_pct = 0.01  # 1% max total fees
        
        # Load from file if provided
        if config_path and os.path.exists(config_path):
            self.load_from_file(config_path)
    
    def load_from_file(self, config_path: str) -> None:
        """Load configuration from JSON file."""
        with open(config_path) as f:
            config = json.load(f)
        
        if 'poll_interval_ms' in config:
            self.poll_interval_ms = config['poll_interval_ms']
        if 'max_concurrent_trades' in config:
            self.max_concurrent_trades = config['max_concurrent_trades']
        if 'execution_timeout_s' in config:
            self.execution_timeout_s = config['execution_timeout_s']
        if 'restart_delay_s' in config:
            self.restart_delay_s = config['restart_delay_s']
        if 'cb_max_drawdown' in config:
            self.cb_max_drawdown = config['cb_max_drawdown']
        if 'cb_max_latency_ms' in config:
            self.cb_max_latency_ms = config['cb_max_latency_ms']
        if 'cb_max_consecutive_loss' in config:
            self.cb_max_consecutive_loss = config['cb_max_consecutive_loss']
        if 'cb_max_exposure' in config:
            self.cb_max_exposure = config['cb_max_exposure']
        if 'cb_max_daily_loss' in config:
            self.cb_max_daily_loss = config['cb_max_daily_loss']


# ============================================================================
# Monitoring & Metrics
# ============================================================================

class Metrics:
    """Metrics tracking for the arbitrage system."""
    
    def __init__(self):
        self.start_time = datetime.now()
        self.messages_processed = 0
        self.opportunities_detected = 0
        self.trades_executed = 0
        self.trades_failed = 0
        self.total_profit_usd = 0.0
        self.circuit_breaker_trips = 0
        self.latency_samples: list[float] = []
    
    def record_message(self) -> None:
        """Record a message processed."""
        self.messages_processed += 1
    
    def record_opportunity(self) -> None:
        """Record an opportunity detected."""
        self.opportunities_detected += 1
    
    def record_trade(self, success: bool, profit_usd: Optional[float] = None) -> None:
        """Record a trade execution."""
        if success:
            self.trades_executed += 1
            if profit_usd is not None:
                self.total_profit_usd += profit_usd
        else:
            self.trades_failed += 1
    
    def record_circuit_breaker(self) -> None:
        """Record a circuit breaker trip."""
        self.circuit_breaker_trips += 1
    
    def record_latency(self, latency_ms: float) -> None:
        """Record a latency sample."""
        self.latency_samples.append(latency_ms)
        # Keep only last 100 samples
        if len(self.latency_samples) > 100:
            self.latency_samples = self.latency_samples[-100:]
    
    def avg_latency_ms(self) -> float:
        """Get average latency."""
        if not self.latency_samples:
            return 0.0
        return sum(self.latency_samples) / len(self.latency_samples)
    
    def get_summary(self) -> dict:
        """Get metrics summary."""
        return {
            'uptime_s': (datetime.now() - self.start_time).total_seconds(),
            'messages_processed': self.messages_processed,
            'opportunities_detected': self.opportunities_detected,
            'trades_executed': self.trades_executed,
            'trades_failed': self.trades_failed,
            'total_profit_usd': round(self.total_profit_usd, 2),
            'circuit_breaker_trips': self.circuit_breaker_trips,
            'avg_latency_ms': round(self.avg_latency_ms(), 2),
            'trades_executed_per_hour': round(
                self.trades_executed / max((datetime.now() - self.start_time).total_seconds() / 3600, 0.001), 2
            ),
        }


# ============================================================================
# Main Orchestrator
# ============================================================================

class ArbitrageOrchestrator:
    """Main orchestrator for the arbitrage system."""
    
    def __init__(self, config: Config):
        self.config = config
        
        # Initialize components
        self.engine = ArbitrageEngine()
        self.metrics = Metrics()
        
        # Circuit breaker
        self.circuit_breaker = CircuitBreaker(
            max_drawdown=config.cb_max_drawdown,
            max_consecutive_loss=config.cb_max_consecutive_loss,
            max_latency_ms=config.cb_max_latency_ms,
            max_exposure=config.cb_max_exposure,
            max_daily_loss=config.cb_max_daily_loss,
        )
        
        # Execution wrapper
        self.execution_wrapper = AtomicExecutionWrapper(self.engine, self.circuit_breaker)
        
        # Clients (will be set up later)
        self.polymarket_client: Optional[PolymarketClient] = None
        self.kalshi_client: Optional[KalshiClient] = None
        
        # Running state
        self.running = False
        self.shutdown_event = asyncio.Event()
        
        logger.info("ArbitrageOrchestrator initialized")
    
    async def connect_clients(self) -> None:
        """Connect to WebSocket clients."""
        try:
            # Create clients using the factory function
            from arbitrage_system.src.data_ingestion import create_clients
            
            def on_poly_update(snapshot):
                asyncio.create_task(self.on_order_book_update(snapshot))
            
            def on_kalshi_update(snapshot):
                asyncio.create_task(self.on_order_book_update(snapshot))
            
            self.polymarket_client, self.kalshi_client, self.matcher = create_clients(
                on_poly_order_book=on_poly_update,
                on_kalshi_order_book=on_kalshi_update,
            )
            logger.info("WebSocket clients connected successfully")
        except Exception as e:
            logger.error(f"Failed to connect WebSocket clients: {e}")
            raise
    
    async def disconnect_clients(self) -> None:
        """Disconnect WebSocket clients."""
        if self.polymarket_client:
            await self.polymarket_client.close()
            logger.info("Polymarket client disconnected")
        
        if self.kalshi_client:
            await self.kalshi_client.close()
            logger.info("Kalshi client disconnected")
    
    async def on_order_book_update(
        self,
        snapshot: OrderBookSnapshot,
    ) -> None:
        """Handle order book update."""
        self.metrics.record_message()
        
        # Measure latency
        latency_ms = (datetime.now() - snapshot.timestamp).total_seconds() * 1000
        self.metrics.record_latency(latency_ms)
        
        # Check circuit breaker
        if not self.circuit_breaker.check_latency(latency_ms):
            logger.warning(f"High latency detected: {latency_ms:.2f}ms")
            return
        
        # Route to appropriate handler
        if snapshot.venue == Venue.POLYMARKET:
            self.engine.on_poly_update(snapshot)
        elif snapshot.venue == Venue.KALSHI:
            self.engine.on_kalshi_update(snapshot)
        
        # Check for opportunities
        opportunities = self.engine.get_opportunities()
        if opportunities:
            self.metrics.record_opportunity()
            await self.handle_opportunities(opportunities)
    
    async def handle_opportunities(
        self,
        opportunities: list[ArbitrageOpportunity],
    ) -> None:
        """Handle detected opportunities."""
        for opp in opportunities:
            try:
                # Check profitability
                if not opp.is_profitable():
                    logger.debug(f"Opportunity not profitable: {opp.event_name}")
                    continue
                
                # Check profit margin
                if opp.net_spread <= 0:
                    logger.debug(f"Negative net spread: {opp.net_spread:.6f}")
                    continue
                
                # Execute arbitrage
                logger.info(
                    f"Executing arbitrage: {opp.event_name} "
                    f"(Net profit: ${opp.net_spread:.4f})"
                )
                
                success, poly_report, kalshi_report = await self.execution_wrapper.execute_arbitrage(
                    opp, quantity=100.0
                )
                
                if success:
                    self.metrics.record_trade(
                        success=True,
                        profit_usd=opp.net_spread * 100  # $100 quantity
                    )
                    logger.info(
                        f"Arbitrage executed successfully: "
                        f"Poly: {poly_report.order_id}, "
                        f"Kalshi: {kalshi_report.order_id}"
                    )
                else:
                    self.metrics.record_trade(success=False)
                    logger.warning("Arbitrage execution failed")
            
            except Exception as e:
                logger.error(f"Error handling opportunity: {e}")
                self.metrics.record_trade(success=False)
    
    async def run_loop(self) -> None:
        """Main event loop."""
        self.running = True
        
        logger.info("Starting arbitrage orchestrator loop...")
        
        while not self.shutdown_event.is_set():
            try:
                # Check circuit breaker
                if self.circuit_breaker.is_open():
                    logger.warning("Circuit breaker is open - waiting...")
                    await asyncio.sleep(self.config.restart_delay_s)
                    continue
                
                # Process clients
                if self.polymarket_client:
                    await self.process_polymarket_client()
                
                if self.kalshi_client:
                    await self.process_kalshi_client()
                
                # Small delay to prevent tight loop
                await asyncio.sleep(self.config.poll_interval_ms / 1000)
            
            except asyncio.CancelledError:
                logger.info("Loop cancelled")
                break
            except Exception as e:
                logger.error(f"Error processing loop iteration: {e}")
                await asyncio.sleep(self.config.restart_delay_s)
        
        self.running = False
        logger.info("Main loop ended")
    
    async def process_polymarket_client(self) -> None:
        """Process Polymarket client updates."""
        if not self.polymarket_client:
            return
        
        try:
            # Get latest order book
            snapshot = await self.polymarket_client.get_order_book("test-market")
            if snapshot:
                await self.on_order_book_update(snapshot)
        except Exception as e:
            logger.error(f"Error processing Polymarket client: {e}")
    
    async def process_kalshi_client(self) -> None:
        """Process Kalshi client updates."""
        if not self.kalshi_client:
            return
        
        try:
            # Get latest order book
            snapshot = await self.kalshi_client.get_order_book("test-market")
            if snapshot:
                await self.on_order_book_update(snapshot)
        except Exception as e:
            logger.error(f"Error processing Kalshi client: {e}")
    
    async def run(self) -> None:
        """Run the orchestrator."""
        # Connect clients
        try:
            await self.connect_clients()
        except Exception as e:
            logger.error(f"Failed to connect clients: {e}")
            return
        
        # Setup signal handlers
        loop = asyncio.get_event_loop()
        
        def signal_handler(sig, frame):
            logger.info(f"Received signal {sig}")
            self.shutdown_event.set()
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Run main loop
        try:
            await self.run_loop()
        except Exception as e:
            logger.error(f"Error during execution: {e}")
        finally:
            # Disconnect clients
            await self.disconnect_clients()
            
            # Log final metrics
            metrics_summary = self.metrics.get_summary()
            logger.info(f"Final metrics: {json.dumps(metrics_summary, indent=2)}")
            
            logger.info("Orchestrator shutdown complete")


# ============================================================================
# Factory Functions
# ============================================================================

def create_orchestrator(config_path: Optional[str] = None) -> ArbitrageOrchestrator:
    """Create orchestrator with configuration."""
    config = Config(config_path)
    return ArbitrageOrchestrator(config)


# ============================================================================
# Main Entry Point
# ============================================================================

async def main(config_path: Optional[str] = None) -> None:
    """Main entry point."""
    orchestrator = create_orchestrator(config_path)
    await orchestrator.run()


if __name__ == "__main__":
    config_path = None
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
    
    asyncio.run(main(config_path))
