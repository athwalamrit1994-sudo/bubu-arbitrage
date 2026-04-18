"""Metrics collection for Arbitrage System v2.0."""

import time
from typing import Dict, Any, Optional
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import threading


@dataclass
class TradeMetrics:
    """Trade execution metrics."""
    total_trades: int = 0
    successful_trades: int = 0
    failed_trades: int = 0
    total_profit: float = 0.0
    total_fees: float = 0.0
    avg_execution_time_ms: float = 0.0
    win_rate: float = 0.0


@dataclass
class LatencyMetrics:
    """Latency tracking metrics."""
    price_fetch_ms: float = 0.0
    opportunity_detection_ms: float = 0.0
    order_execution_ms: float = 0.0
    total_roundtrip_ms: float = 0.0


@dataclass
class ArbitrageMetrics:
    """Arbitrage-specific metrics."""
    opportunities_detected: int = 0
    opportunities_executed: int = 0
    avg_spread_captured: float = 0.0
    best_spread: float = 0.0
    worst_spread: float = 0.0


class MetricsCollector:
    """Centralized metrics collector."""
    
    def __init__(self):
        self._lock = threading.Lock()
        self._trade_metrics = TradeMetrics()
        self._latency_metrics = defaultdict(list)
        self._arbitrage_metrics = ArbitrageMetrics()
        self._counters: Dict[str, int] = defaultdict(int)
        self._gauges: Dict[str, float] = defaultdict(float)
        self._histograms: Dict[str, list] = defaultdict(list)
        self._start_time = datetime.utcnow()
    
    def record_trade(
        self,
        profit: float,
        execution_time_ms: float,
        success: bool = True,
        fees: float = 0.0
    ):
        """Record trade execution."""
        with self._lock:
            self._trade_metrics.total_trades += 1
            self._trade_metrics.total_profit += profit
            self._trade_metrics.total_fees += fees
            
            if success:
                self._trade_metrics.successful_trades += 1
            else:
                self._trade_metrics.failed_trades += 1
            
            # Update average execution time
            n = self._trade_metrics.total_trades
            old_avg = self._trade_metrics.avg_execution_time_ms
            self._trade_metrics.avg_execution_time_ms = (
                (old_avg * (n - 1) + execution_time_ms) / n
            )
            
            # Update win rate
            if self._trade_metrics.total_trades > 0:
                self._trade_metrics.win_rate = (
                    self._trade_metrics.successful_trades / 
                    self._trade_metrics.total_trades
                )
    
    def record_latency(self, metric_name: str, latency_ms: float):
        """Record latency measurement."""
        with self._lock:
            self._latency_metrics[metric_name].append(latency_ms)
            # Keep only last 100 measurements
            if len(self._latency_metrics[metric_name]) > 100:
                self._latency_metrics[metric_name] = self._latency_metrics[metric_name][-100:]
    
    def record_opportunity(self, spread: float, executed: bool = False):
        """Record arbitrage opportunity."""
        with self._lock:
            self._arbitrage_metrics.opportunities_detected += 1
            
            # Update spread metrics
            if self._arbitrage_metrics.opportunities_detected == 1:
                self._arbitrage_metrics.best_spread = spread
                self._arbitrage_metrics.worst_spread = spread
            else:
                self._arbitrage_metrics.best_spread = max(
                    self._arbitrage_metrics.best_spread, spread
                )
                self._arbitrage_metrics.worst_spread = min(
                    self._arbitrage_metrics.worst_spread, spread
                )
            
            # Update average spread
            n = self._arbitrage_metrics.opportunities_detected
            old_avg = self._arbitrage_metrics.avg_spread_captured
            self._arbitrage_metrics.avg_spread_captured = (
                (old_avg * (n - 1) + spread) / n
            )
            
            if executed:
                self._arbitrage_metrics.opportunities_executed += 1
    
    def increment_counter(self, name: str, value: int = 1):
        """Increment a counter metric."""
        with self._lock:
            self._counters[name] += value
    
    def set_gauge(self, name: str, value: float):
        """Set a gauge metric."""
        with self._lock:
            self._gauges[name] = value
    
    def record_histogram(self, name: str, value: float):
        """Record a histogram value."""
        with self._lock:
            self._histograms[name].append(value)
            # Keep last 1000 values
            if len(self._histograms[name]) > 1000:
                self._histograms[name] = self._histograms[name][-1000:]
    
    def get_latency_stats(self, metric_name: str) -> Dict[str, float]:
        """Get latency statistics for a metric."""
        with self._lock:
            values = self._latency_metrics.get(metric_name, [])
            if not values:
                return {"p50": 0.0, "p95": 0.0, "p99": 0.0, "avg": 0.0}
            
            sorted_values = sorted(values)
            n = len(sorted_values)
            
            return {
                "p50": sorted_values[int(n * 0.5)],
                "p95": sorted_values[int(n * 0.95)] if n >= 20 else sorted_values[-1],
                "p99": sorted_values[int(n * 0.99)] if n >= 100 else sorted_values[-1],
                "avg": sum(values) / len(values)
            }
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all metrics as dictionary."""
        with self._lock:
            uptime = (datetime.utcnow() - self._start_time).total_seconds()
            
            return {
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "uptime_seconds": uptime,
                "trade_metrics": {
                    "total_trades": self._trade_metrics.total_trades,
                    "successful_trades": self._trade_metrics.successful_trades,
                    "failed_trades": self._trade_metrics.failed_trades,
                    "total_profit": round(self._trade_metrics.total_profit, 4),
                    "total_fees": round(self._trade_metrics.total_fees, 4),
                    "net_pnl": round(self._trade_metrics.total_profit - self._trade_metrics.total_fees, 4),
                    "avg_execution_time_ms": round(self._trade_metrics.avg_execution_time_ms, 2),
                    "win_rate": round(self._trade_metrics.win_rate, 4)
                },
                "arbitrage_metrics": {
                    "opportunities_detected": self._arbitrage_metrics.opportunities_detected,
                    "opportunities_executed": self._arbitrage_metrics.opportunities_executed,
                    "execution_rate": round(
                        self._arbitrage_metrics.opportunities_executed / max(self._arbitrage_metrics.opportunities_detected, 1), 
                        4
                    ),
                    "avg_spread": round(self._arbitrage_metrics.avg_spread_captured, 4),
                    "best_spread": round(self._arbitrage_metrics.best_spread, 4),
                    "worst_spread": round(self._arbitrage_metrics.worst_spread, 4)
                },
                "latency_metrics": {
                    name: self.get_latency_stats(name)
                    for name in self._latency_metrics.keys()
                },
                "counters": dict(self._counters),
                "gauges": dict(self._gauges)
            }
    
    def get_prometheus_format(self) -> str:
        """Export metrics in Prometheus format."""
        lines = []
        metrics = self.get_all_metrics()
        
        # Trade metrics
        lines.append("# HELP arbitrage_trades_total Total number of trades")
        lines.append("# TYPE arbitrage_trades_total counter")
        lines.append(f'arbitrage_trades_total {{status="executed"}} {metrics["trade_metrics"]["successful_trades"]}')
        lines.append(f'arbitrage_trades_total {{status="failed"}} {metrics["trade_metrics"]["failed_trades"]}')
        
        # PnL
        lines.append("# HELP arbitrage_pnl_total Total P&L")
        lines.append("# TYPE arbitrage_pnl_total gauge")
        lines.append(f'arbitrage_pnl_total {metrics["trade_metrics"]["net_pnl"]}')
        
        # Latency
        lines.append("# HELP arbitrage_latency_ms Latency in milliseconds")
        lines.append("# TYPE arbitrage_latency_ms gauge")
        for name, stats in metrics["latency_metrics"].items():
            lines.append(f'arbitrage_latency_ms{{metric="{name}",quantile="0.50"}} {stats["p50"]}')
            lines.append(f'arbitrage_latency_ms{{metric="{name}",quantile="0.95"}} {stats["p95"]}')
        
        return "\n".join(lines)


# Global metrics instance
_global_metrics: Optional[MetricsCollector] = None


def get_metrics() -> MetricsCollector:
    """Get global metrics collector."""
    global _global_metrics
    
    if _global_metrics is None:
        _global_metrics = MetricsCollector()
    
    return _global_metrics


def reset_metrics():
    """Reset global metrics (for testing)."""
    global _global_metrics
    _global_metrics = MetricsCollector()
