"""Production Trading Bot v2.0 for Arbitrage System."""

import asyncio
import logging
import signal
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Any
from pathlib import Path

from src.execution.engine import ExecutionEngine, ExecutionMode, ExecutionStatus
from src.execution.arb_detector import ArbDetector, ArbOpportunity
from src.execution.orderbook import AggregatedBook
from src.exchanges.abstract_exchange import AbstractExchange
from src.risk.manager import RiskManager, RiskLimits
from src.monitoring.dashboard import MonitoringDashboard
from src.core.fee_calculator import FeeCalculator


@dataclass
class TradingBotConfig:
    """Trading bot configuration."""
    mode: ExecutionMode = ExecutionMode.DRY_RUN
    scan_interval_ms: int = 100
    min_opportunity_size: Decimal = Decimal("5.0")
    max_concurrent_trades: int = 5
    enable_monitoring: bool = True
    prometheus_port: int = 8000
    risk_limits: Optional[RiskLimits] = None


class ProductionTradingBot:
    """Production-ready arbitrage trading bot."""
    
    def __init__(self, config: TradingBotConfig):
        self.config = config
        self.logger = logging.getLogger("trading_bot")
        
        # Core components
        self.execution_engine = ExecutionEngine(mode=config.mode)
        self.arb_detector: Optional[ArbDetector] = None
        self.risk_manager = RiskManager(config.risk_limits or RiskLimits())
        self.fee_calculator = FeeCalculator()
        
        # Monitoring
        self.dashboard: Optional[MonitoringDashboard] = None
        if config.enable_monitoring:
            self.dashboard = MonitoringDashboard(config.prometheus_port)
        
        # State
        self._exchanges: Dict[str, AbstractExchange] = {}
        self._running = False
        self._trades_active = 0
        self._shutdown_event = asyncio.Event()
        
        # Statistics
        self._stats = {
            "opportunities_detected": 0,
            "opportunities_executed": 0,
            "total_pnl": Decimal("0"),
            "start_time": None,
            "trades_today": 0
        }
    
    def register_exchange(self, name: str, exchange: AbstractExchange) -> None:
        """Register an exchange for trading."""
        self._exchanges[name] = exchange
        self.execution_engine.register_exchange(name, exchange)
        self.logger.info(f"Registered exchange: {name}")
    
    def setup_arbitrage_detection(self, min_spread_pct: Decimal = Decimal("0.005")) -> None:
        """Set up arbitrage detection."""
        self.arb_detector = ArbDetector(
            min_spread_pct=min_spread_pct,
            calculator=self.fee_calculator
        )
        
        # Set up opportunity callback
        self.arb_detector.set_opportunity_callback(self._on_opportunity)
        
        self.logger.info(f"Arbitrage detection configured with {min_spread_pct:.2%} minimum spread")
    
    async def start(self) -> None:
        """Start the trading bot."""
        if self._running:
            self.logger.warning("Bot already running")
            return
        
        self._running = True
        self._stats["start_time"] = datetime.utcnow()
        
        # Start dashboard if enabled
        if self.dashboard:
            await self.dashboard.start()
        
        # Set up signal handlers
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.stop()))
        
        self.logger.info(f"Trading bot started in {self.config.mode.name} mode")
        
        # Start main loop
        try:
            await self._main_loop()
        except Exception as e:
            self.logger.error(f"Main loop error: {e}")
        finally:
            await self.stop()
    
    async def stop(self) -> None:
        """Stop the trading bot gracefully."""
        if not self._running:
            return
        
        self._running = False
        self._shutdown_event.set()
        
        self.logger.info("Shutting down trading bot...")
        
        # Stop dashboard
        if self.dashboard:
            await self.dashboard.stop()
        
        # Cancel any active orders
        await self._cancel_all_orders()
        
        self.logger.info("Trading bot stopped")
    
    async def _main_loop(self) -> None:
        """Main bot operation loop."""
        while self._running:
            try:
                # Check risk limits
                if not self.risk_manager._trading_enabled:
                    self.logger.warning("Trading disabled by risk manager")
                    await asyncio.sleep(60)
                    continue
                
                # Scan for opportunities
                if self.arb_detector:
                    opportunities = await self._scan_opportunities()
                    
                    # Process top opportunities
                    for opp in opportunities[:self.config.max_concurrent_trades]:
                        if self._can_execute():
                            await self._execute_opportunity(opp)
                
                # Wait for next scan
                await asyncio.wait_for(
                    self._shutdown_event.wait(),
                    timeout=self.config.scan_interval_ms / 1000.0
                )
                break
                
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.logger.error(f"Main loop error: {e}")
                await asyncio.sleep(1)
    
    async def _scan_opportunities(self) -> List[ArbOpportunity]:
        """Scan for arbitrage opportunities across exchanges."""
        if not self.arb_detector:
            return []
        
        opportunities = []
        
        # Collect order books from all exchanges
        exchange_books = {}
        for name, exchange in self._exchanges.items():
            try:
                # Get available markets
                markets = await exchange.get_available_markets()
                
                for market in markets[:10]:  # Limit to prevent overload
                    try:
                        order_book = await exchange.get_order_book(market)
                        if order_book:
                            key = f"{exchange.name}:{market}"
                            exchange_books[key] = order_book
                    except Exception as e:
                        self.logger.debug(f"Failed to get order book for {market}: {e}")
                        
            except Exception as e:
                self.logger.warning(f"Failed to scan {name}: {e}")
        
        # Detect opportunities
        opportunities = self.arb_detector.scan_cross_exchange(exchange_books)
        
        # Update metrics
        self._stats["opportunities_detected"] += len(opportunities)
        
        if self.dashboard:
            for opp in opportunities:
                self.dashboard.metrics.record_opportunity(
                    market=opp.market,
                    exchange_pair=f"{opp.buy_exchange}-{opp.sell_exchange}",
                    bid=opp.sell_price,
                    ask=opp.buy_price,
                    spread_pct=opp.gross_spread_pct,
                    confidence=opp.confidence
                )
        
        return opportunities
    
    async def _execute_opportunity(self, opportunity: ArbOpportunity) -> Optional[Any]:
        """Execute an arbitrage opportunity."""
        # Validate with risk manager
        can_trade, reason = self.risk_manager.can_execute(
            opportunity.market,
            opportunity.buy_exchange,
            opportunity.estimated_size
        )
        
        if not can_trade:
            self.logger.info(f"Trade blocked by risk manager: {reason}")
            return None
        
        self._trades_active += 1
        
        try:
            # Execute via execution engine
            result = await self.execution_engine.execute_opportunity(
                opportunity,
                size=opportunity.estimated_size
            )
            
            # Record trade
            if result.success:
                self._stats["opportunities_executed"] += 1
                self._stats["total_pnl"] += result.actual_profit
                self._stats["trades_today"] += 1
                
                # Update risk manager
                self.risk_manager.record_trade(
                    pnl=result.actual_profit,
                    latency_ms=result.execution_time_ms,
                    success=True
                )
                
                # Update metrics
                if self.dashboard:
                    self.dashboard.metrics.record_trade(
                        success=True,
                        exchange=opportunity.buy_exchange,
                        market=opportunity.market,
                        pnl=result.actual_profit,
                        latency_ms=result.execution_time_ms,
                        spread=opportunity.gross_spread
                    )
                
                self.logger.info(f"Trade executed: +${result.actual_profit:.2f} profit")
            else:
                # Record failed trade
                self.risk_manager.record_trade(
                    pnl=Decimal("0"),
                    latency_ms=result.execution_time_ms,
                    success=False
                )
                
                if self.dashboard:
                    self.dashboard.metrics.record_trade(
                        success=False,
                        exchange=opportunity.buy_exchange,
                        market=opportunity.market,
                        pnl=Decimal("0"),
                        latency_ms=result.execution_time_ms,
                        spread=opportunity.gross_spread
                    )
                
                self.logger.warning(f"Trade failed: {result.errors}")
            
            return result
            
        except Exception as e:
            self.logger.error(f"Execution error: {e}")
            return None
        finally:
            self._trades_active -= 1
    
    def _can_execute(self) -> bool:
        """Check if bot can execute more trades."""
        return (
            self._running and
            self._trades_active < self.config.max_concurrent_trades and
            self.risk_manager.can_execute("test", "test", Decimal("1"))[0]
        )
    
    def _on_opportunity(self, opportunity: ArbOpportunity) -> bool:
        """Callback when opportunity is detected."""
        # Optional: filter opportunities here
        return opportunity.confidence >= 0.7
    
    async def _cancel_all_orders(self) -> None:
        """Cancel all active orders on all exchanges."""
        for name, exchange in self._exchanges.items():
            try:
                await exchange.cancel_all_orders()
                self.logger.info(f"Cancelled all orders on {name}")
            except Exception as e:
                self.logger.error(f"Failed to cancel orders on {name}: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get bot statistics."""
        runtime = 0
        if self._stats["start_time"]:
            runtime = (datetime.utcnow() - self._stats["start_time"]).total_seconds()
        
        return {
            "mode": self.config.mode.name,
            "running": self._running,
            "active_trades": self._trades_active,
            "opportunities_detected": self._stats["opportunities_detected"],
            "opportunities_executed": self._stats["opportunities_executed"],
            "total_pnl": float(self._stats["total_pnl"]),
            "trades_today": self._stats["trades_today"],
            "runtime_seconds": runtime,
            "exchanges": list(self._exchanges.keys())
        }
    
    def export_stats(self, filepath: str) -> None:
        """Export stats to JSON file."""
        import json
        
        stats = self.get_stats()
        
        with open(filepath, 'w') as f:
            json.dump(stats, f, indent=2)
        
        self.logger.info(f"Stats exported to {filepath}")


class TradingBotFactory:
    """Factory for creating trading bots."""
    
    @staticmethod
    def create_dry_run_bot() -> ProductionTradingBot:
        """Create a dry-run bot for testing."""
        config = TradingBotConfig(
            mode=ExecutionMode.DRY_RUN,
            enable_monitoring=True
        )
        return ProductionTradingBot(config)
    
    @staticmethod
    def create_paper_trading_bot() -> ProductionTradingBot:
        """Create a paper trading bot."""
        config = TradingBotConfig(
            mode=ExecutionMode.PAPER_TRADING,
            enable_monitoring=True
        )
        return ProductionTradingBot(config)
    
    @staticmethod
    def create_live_bot(risk_limits: Optional[RiskLimits] = None, 
                       require_confirmation: bool = True) -> ProductionTradingBot:
        """Create a live trading bot."""
        if require_confirmation:
            # This would prompt for confirmation in practice
            pass
        
        config = TradingBotConfig(
            mode=ExecutionMode.LIVE_TRADING,
            enable_monitoring=True,
            risk_limits=risk_limits
        )
        return ProductionTradingBot(config)
