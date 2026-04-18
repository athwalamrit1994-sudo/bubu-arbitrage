"""Monitoring Dashboard v2 for Arbitrage System."""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from enum import Enum, auto
from typing import Dict, List, Optional, Any
from collections import deque

try:
    import prometheus_client
    from prometheus_client import Counter, Gauge, Histogram, Info
    from prometheus_client.exposition import start_http_server
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False


class MetricType(Enum):
    """Metric types."""
    COUNTER = auto()
    GAUGE = auto()
    HISTOGRAM = auto()


@dataclass
class TradeMetrics:
    """Trade execution metrics."""
    total_trades: int = 0
    successful_trades: int = 0
    failed_trades: int = 0
    total_volume: Decimal = Decimal("0")
    total_pnl: Decimal = Decimal("0")
    avg_fill_latency_ms: float = 0.0
    avg_spread_captured: Decimal = Decimal("0")
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class MarketMetrics:
    """Market data metrics."""
    active_feeds: int = 0
    disconnected_feeds: int = 0
    avg_latency_ms: float = 0.0
    messages_per_second: float = 0.0
    last_update: Optional[datetime] = None


@dataclass
class SystemHealth:
    """System health status."""
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    disk_usage: float = 0.0
    uptime_seconds: int = 0
    last_check: datetime = field(default_factory=datetime.utcnow)
    status: str = "healthy"  # healthy, degraded, critical


class MetricsCollector:
    """Collects and stores system metrics."""
    
    def __init__(self, retention_window: int = 86400, max_samples: int = 10000):
        """Initialize metrics collector.
        
        Args:
            retention_window: Data retention in seconds (default 24h)
            max_samples: Maximum samples to retain in memory
        """
        self.logger = logging.getLogger("metrics_collector")
        self.retention_window = retention_window
        self.max_samples = max_samples
        
        # Prometheus metrics (if available)
        if PROMETHEUS_AVAILABLE:
            self.trades_total = Counter(
                'arbitrage_trades_total',
                'Total number of trades',
                ['status', 'exchange']
            )
            self.trade_pnl = Gauge(
                'arbitrage_trade_pnl',
                'Trade PnL',
                ['exchange', 'market']
            )
            self.fill_latency = Histogram(
                'arbitrage_fill_latency_ms',
                'Fill latency in milliseconds',
                buckets=[10, 25, 50, 100, 250, 500, 1000, 2500, 5000]
            )
            self.spread_captured = Gauge(
                'arbitrage_spread_captured',
                'Spread captured per trade',
                ['market']
            )
            self.markets_active = Gauge(
                'arbitrage_markets_active',
                'Number of active markets being monitored'
            )
            self.arbitrage_opportunities = Counter(
                'arbitrage_opportunities_total',
                'Total arbitrage opportunities detected',
                ['market', 'exchanges']
            )
            self.system_info = Info(
                'arbitrage_system_info',
                'System information'
            )
        else:
            self.trades_total = None
            self.trade_pnl = None
            self.fill_latency = None
            self.spread_captured = None
            self.markets_active = None
            self.arbitrage_opportunities = None
            self.system_info = None
            self.logger.warning("Prometheus client not available, metrics disabled")
        
        # In-memory metrics
        self._trade_history: deque = deque(maxlen=max_samples)
        self._latency_history: deque = deque(maxlen=1000)
        self._opportunity_history: deque = deque(maxlen=1000)
        self._health_history: deque = deque(maxlen=100)
        
        # Current state
        self._active_opportunities: Dict[str, Any] = {}
        self._exchange_health: Dict[str, Dict[str, Any]] = {}
        self._market_status: Dict[str, Dict[str, Any]] = {}
        
        self._start_time = datetime.utcnow()
    
    def record_trade(self, success: bool, exchange: str, market: str,
                    pnl: Decimal, latency_ms: float, spread: Decimal) -> None:
        """Record a trade execution."""
        status = "success" if success else "failed"
        
        # Prometheus metrics (if available)
        if PROMETHEUS_AVAILABLE and self.trades_total:
            self.trades_total.labels(status=status, exchange=exchange).inc()
            if success and self.trade_pnl:
                self.trade_pnl.labels(exchange=exchange, market=market).set(float(pnl))
                self.fill_latency.observe(latency_ms)
                self.spread_captured.labels(market=market).set(float(spread))
        
        # In-memory metrics
        self._trade_history.append({
            "timestamp": datetime.utcnow(),
            "success": success,
            "exchange": exchange,
            "market": market,
            "pnl": float(pnl),
            "latency_ms": latency_ms,
            "spread": float(spread)
        })
    
    def record_opportunity(self, market: str, exchange_pair: str, 
                          bid: Decimal, ask: Decimal, spread_pct: Decimal,
                          confidence: float) -> None:
        """Record an arbitrage opportunity."""
        if PROMETHEUS_AVAILABLE and self.arbitrage_opportunities:
            self.arbitrage_opportunities.labels(
                market=market, exchanges=exchange_pair
            ).inc()
        
        self._opportunity_history.append({
            "timestamp": datetime.utcnow(),
            "market": market,
            "exchanges": exchange_pair,
            "bid": float(bid),
            "ask": float(ask),
            "spread_pct": float(spread_pct),
            "confidence": confidence
        })
        
        # Track active opportunities
        self._active_opportunities[market] = {
            "exchanges": exchange_pair,
            "spread_pct": float(spread_pct),
            "confidence": confidence,
            "timestamp": datetime.utcnow()
        }
    
    def update_market_status(self, market: str, exchange: str,
                            is_active: bool, latency_ms: Optional[float] = None) -> None:
        """Update market status."""
        key = f"{exchange}:{market}"
        self._market_status[key] = {
            "market": market,
            "exchange": exchange,
            "is_active": is_active,
            "latency_ms": latency_ms,
            "last_update": datetime.utcnow()
        }
        
        # Update Prometheus gauge with active markets count (if available)
        if PROMETHEUS_AVAILABLE and self.markets_active:
            active_count = sum(1 for m in self._market_status.values() if m["is_active"])
            self.markets_active.set(active_count)
    
    def update_exchange_health(self, exchange: str, is_healthy: bool,
                            latency_ms: float, error_rate: float) -> None:
        """Update exchange health status."""
        self._exchange_health[exchange] = {
            "is_healthy": is_healthy,
            "latency_ms": latency_ms,
            "error_rate": error_rate,
            "last_update": datetime.utcnow()
        }
    
    def record_system_health(self, cpu: float, memory: float, disk: float) -> None:
        """Record system health metrics."""
        status = "healthy"
        if cpu > 90 or memory > 90 or disk > 95:
            status = "critical"
        elif cpu > 70 or memory > 80:
            status = "degraded"
        
        uptime = (datetime.utcnow() - self._start_time).total_seconds()
        
        health = SystemHealth(
            cpu_usage=cpu,
            memory_usage=memory,
            disk_usage=disk,
            uptime_seconds=int(uptime),
            status=status
        )
        
        self._health_history.append({
            "timestamp": health.last_check,
            "cpu": health.cpu_usage,
            "memory": health.memory_usage,
            "disk": health.disk_usage,
            "status": health.status
        })
    
    def get_trade_summary(self, window_hours: int = 24) -> Dict[str, Any]:
        """Get trade summary for the specified window."""
        cutoff = datetime.utcnow() - timedelta(hours=window_hours)
        
        trades_in_window = [t for t in self._trade_history if t["timestamp"] > cutoff]
        
        if not trades_in_window:
            return {
                "period_hours": window_hours,
                "total_trades": 0,
                "success_rate": 0.0,
                "total_pnl": 0.0,
                "avg_latency_ms": 0.0
            }
        
        total = len(trades_in_window)
        successful = sum(1 for t in trades_in_window if t["success"])
        total_pnl = sum(t["pnl"] for t in trades_in_window if t["success"])
        avg_latency = sum(t["latency_ms"] for t in trades_in_window) / total
        
        return {
            "period_hours": window_hours,
            "total_trades": total,
            "successful_trades": successful,
            "failed_trades": total - successful,
            "success_rate": successful / total,
            "total_pnl": total_pnl,
            "avg_latency_ms": avg_latency
        }
    
    def get_market_summary(self) -> Dict[str, Any]:
        """Get current market summary."""
        active = sum(1 for m in self._market_status.values() if m["is_active"])
        
        # Calculate average latency
        latencies = [
            m["latency_ms"] for m in self._market_status.values()
            if m["latency_ms"] is not None
        ]
        avg_latency = sum(latencies) / len(latencies) if latencies else 0
        
        return {
            "active_markets": active,
            "total_markets": len(self._market_status),
            "avg_latency_ms": avg_latency,
            "exchange_health": {
                name: {
                    "healthy": data["is_healthy"],
                    "error_rate": data["error_rate"]
                }
                for name, data in self._exchange_health.items()
            }
        }
    
    def get_health_summary(self) -> Dict[str, Any]:
        """Get system health summary."""
        if not self._health_history:
            return {"status": "unknown", "message": "No health data available"}
        
        latest = dict(self._health_history[-1])
        latest["uptime_seconds"] = (datetime.utcnow() - self._start_time).total_seconds()
        
        return latest
    
    def get_opportunities_summary(self, window_minutes: int = 60) -> Dict[str, Any]:
        """Get opportunities summary."""
        cutoff = datetime.utcnow() - timedelta(minutes=window_minutes)
        
        opps_in_window = [
            o for o in self._opportunity_history if o["timestamp"] > cutoff
        ]
        
        if not opps_in_window:
            return {
                "count": 0,
                "avg_spread_pct": 0.0,
                "avg_confidence": 0.0,
                "max_spread_pct": 0.0
            }
        
        spreads = [o["spread_pct"] for o in opps_in_window]
        confidences = [o["confidence"] for o in opps_in_window]
        
        return {
            "count": len(opps_in_window),
            "avg_spread_pct": sum(spreads) / len(spreads),
            "avg_confidence": sum(confidences) / len(confidences),
            "max_spread_pct": max(spreads)
        }
    
    def export_prometheus(self, port: int = 8000) -> None:
        """Expose Prometheus metrics on the specified port."""
        if PROMETHEUS_AVAILABLE:
            start_http_server(port)
            self.logger.info(f"Prometheus metrics server started on port {port}")
        else:
            self.logger.warning("Prometheus not available, metrics server not started")
    
    def export_to_json(self, filepath: str) -> None:
        """Export all metrics to JSON file."""
        data = {
            "timestamp": datetime.utcnow().isoformat(),
            "trade_summary": self.get_trade_summary(24),
            "market_summary": self.get_market_summary(),
            "health_summary": self.get_health_summary(),
            "opportunities_summary": self.get_opportunities_summary(),
            "exchange_health": self._exchange_health,
            "active_opportunities": self._active_opportunities
        }
        
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2, default=str)
        
        self.logger.info(f"Metrics exported to {filepath}")
    
    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get all dashboard data in one call."""
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "system": self.get_health_summary(),
            "trades": self.get_trade_summary(24),
            "markets": self.get_market_summary(),
            "opportunities": self.get_opportunities_summary(60),
            "active_opportunities_count": len(self._active_opportunities)
        }


class AlertManager:
    """Manages alerts and notifications."""
    
    def __init__(self):
        self.logger = logging.getLogger("alert_manager")
        self._alerts: deque = deque(maxlen=1000)
        self._alert_handlers: List[callable] = []
        self._silenced_until: Optional[datetime] = None
    
    def add_handler(self, handler: callable) -> None:
        """Add an alert handler."""
        self._alert_handlers.append(handler)
    
    def alert(self, level: str, message: str, data: Optional[Dict] = None) -> None:
        """Send an alert."""
        if self._silenced_until and datetime.utcnow() < self._silenced_until:
            return
        
        alert_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "message": message,
            "data": data or {}
        }
        
        self._alerts.append(alert_data)
        
        for handler in self._alert_handlers:
            try:
                handler(alert_data)
            except Exception as e:
                self.logger.error(f"Alert handler error: {e}")
    
    def silence(self, duration_minutes: int) -> None:
        """Silence alerts for specified duration."""
        self._silenced_until = datetime.utcnow() + timedelta(minutes=duration_minutes)
        self.logger.info(f"Alerts silenced for {duration_minutes} minutes")
    
    def get_recent_alerts(self, count: int = 10) -> List[Dict]:
        """Get recent alerts."""
        return list(self._alerts)[-count:]


class MonitoringDashboard:
    """Main monitoring dashboard interface."""
    
    def __init__(self, prometheus_port: int = 8000):
        self.metrics = MetricsCollector()
        self.alerts = AlertManager()
        self.prometheus_port = prometheus_port
        self._running = False
        self._health_check_task = None
    
    async def start(self) -> None:
        """Start the monitoring dashboard."""
        self._running = True
        
        # Start Prometheus server
        self.metrics.export_prometheus(self.prometheus_port)
        
        # Start health check loop
        self._health_check_task = asyncio.create_task(self._health_check_loop())
        
        self.metrics.logger.info("Monitoring dashboard started")
    
    async def stop(self) -> None:
        """Stop the monitoring dashboard."""
        self._running = False
        if self._health_check_task:
            self._health_check_task.cancel()
        self.metrics.logger.info("Monitoring dashboard stopped")
    
    async def _health_check_loop(self) -> None:
        """Periodic health check."""
        try:
            import psutil
            psutil_available = True
        except ImportError:
            psutil_available = False
            self.metrics.logger.warning("psutil not available, system health monitoring disabled")
        
        while self._running:
            try:
                if psutil_available:
                    cpu = psutil.cpu_percent()
                    memory = psutil.virtual_memory().percent
                    disk = psutil.disk_usage('/').percent
                else:
                    # Fallback to basic metrics
                    cpu, memory, disk = 0.0, 0.0, 0.0
                
                self.metrics.record_system_health(cpu, memory, disk)
                
                # Check thresholds (only if psutil available)
                if psutil_available and (cpu > 90 or memory > 90):
                    self.alerts.alert("critical", f"High resource usage: CPU {cpu}%, Memory {memory}%")
                elif psutil_available and (cpu > 70 or memory > 80):
                    self.alerts.alert("warning", f"Elevated resource usage: CPU {cpu}%, Memory {memory}%")
                
            except Exception as e:
                self.metrics.logger.error(f"Health check error: {e}")
            
            await asyncio.sleep(30)  # Check every 30 seconds
    
    def get_dashboard(self) -> Dict[str, Any]:
        """Get complete dashboard data."""
        return self.metrics.get_dashboard_data()
    
    def export_dashboard(self, filepath: str) -> None:
        """Export dashboard data to file."""
        self.metrics.export_to_json(filepath)
