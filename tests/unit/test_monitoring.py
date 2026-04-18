"""Unit tests for monitoring/metrics module."""

import pytest
import threading
import time
from decimal import Decimal

from src.monitoring.metrics import (
    MetricsCollector,
    TradeMetrics,
    LatencyMetrics,
    ArbitrageMetrics,
    get_metrics,
    reset_metrics,
)


class TestTradeMetrics:
    """Tests for TradeMetrics dataclass."""

    def test_default_values(self):
        """Should have default values."""
        metrics = TradeMetrics()
        
        assert metrics.total_trades == 0
        assert metrics.successful_trades == 0
        assert metrics.failed_trades == 0
        assert metrics.total_profit == 0.0
        assert metrics.total_fees == 0.0
        assert metrics.avg_execution_time_ms == 0.0
        assert metrics.win_rate == 0.0


class TestLatencyMetrics:
    """Tests for LatencyMetrics dataclass."""

    def test_default_values(self):
        """Should have default values."""
        metrics = LatencyMetrics()
        
        assert metrics.price_fetch_ms == 0.0
        assert metrics.opportunity_detection_ms == 0.0
        assert metrics.order_execution_ms == 0.0
        assert metrics.total_roundtrip_ms == 0.0


class TestArbitrageMetrics:
    """Tests for ArbitrageMetrics dataclass."""

    def test_default_values(self):
        """Should have default values."""
        metrics = ArbitrageMetrics()
        
        assert metrics.opportunities_detected == 0
        assert metrics.opportunities_executed == 0
        assert metrics.avg_spread_captured == 0.0
        assert metrics.best_spread == 0.0
        assert metrics.worst_spread == 0.0


class TestMetricsCollector:
    """Tests for MetricsCollector."""

    def setup_method(self):
        """Reset metrics before each test."""
        reset_metrics()

    def test_record_trade(self):
        """Should record trade metrics."""
        collector = MetricsCollector()
        
        collector.record_trade(profit=0.05, execution_time_ms=100, success=True, fees=0.01)
        
        metrics = collector.get_all_metrics()
        assert metrics["trade_metrics"]["total_trades"] == 1
        assert metrics["trade_metrics"]["successful_trades"] == 1
        assert metrics["trade_metrics"]["total_profit"] == 0.05

    def test_record_failed_trade(self):
        """Should record failed trade."""
        collector = MetricsCollector()
        
        collector.record_trade(profit=0, execution_time_ms=200, success=False)
        
        metrics = collector.get_all_metrics()
        assert metrics["trade_metrics"]["failed_trades"] == 1
        assert metrics["trade_metrics"]["win_rate"] == 0.0

    def test_record_multiple_trades(self):
        """Should calculate averages correctly."""
        collector = MetricsCollector()
        
        for i in range(5):
            collector.record_trade(profit=0.01 * (i + 1), execution_time_ms=100 * (i + 1), success=True)
        
        metrics = collector.get_all_metrics()
        assert metrics["trade_metrics"]["total_trades"] == 5
        assert metrics["trade_metrics"]["win_rate"] == 1.0
        # Average of 100, 200, 300, 400, 500 = 300
        assert metrics["trade_metrics"]["avg_execution_time_ms"] == 300.0

    def test_record_latency(self):
        """Should record latency metrics."""
        collector = MetricsCollector()
        
        collector.record_latency("price_fetch", 50)
        collector.record_latency("price_fetch", 100)
        collector.record_latency("price_fetch", 150)
        
        stats = collector.get_latency_stats("price_fetch")
        assert stats["p50"] == 100
        assert stats["avg"] == 100.0

    def test_record_opportunity(self):
        """Should record arbitrage opportunity."""
        collector = MetricsCollector()
        
        collector.record_opportunity(spread=0.01, executed=True)
        collector.record_opportunity(spread=0.02, executed=False)
        
        metrics = collector.get_all_metrics()
        assert metrics["arbitrage_metrics"]["opportunities_detected"] == 2
        assert metrics["arbitrage_metrics"]["opportunities_executed"] == 1

    def test_counters(self):
        """Should track counters."""
        collector = MetricsCollector()
        
        collector.increment_counter("opportunities", 1)
        collector.increment_counter("opportunities", 2)
        
        metrics = collector.get_all_metrics()
        assert metrics["counters"]["opportunities"] == 3

    def test_gauges(self):
        """Should track gauges."""
        collector = MetricsCollector()
        
        collector.set_gauge("position_size", 1000.0)
        collector.set_gauge("position_size", 2000.0)
        
        metrics = collector.get_all_metrics()
        assert metrics["gauges"]["position_size"] == 2000.0

    def test_get_all_metrics_structure(self):
        """Should return structured metrics."""
        collector = MetricsCollector()
        
        collector.record_trade(profit=0.05, execution_time_ms=100)
        metrics = collector.get_all_metrics()
        
        assert "timestamp" in metrics
        assert "uptime_seconds" in metrics
        assert "trade_metrics" in metrics
        assert "arbitrage_metrics" in metrics
        assert "latency_metrics" in metrics
        assert "counters" in metrics
        assert "gauges" in metrics

    def test_get_prometheus_format(self):
        """Should export Prometheus format."""
        collector = MetricsCollector()
        
        collector.record_trade(profit=0.05, execution_time_ms=100)
        collector.record_latency("price_fetch", 50)
        
        output = collector.get_prometheus_format()
        
        assert "arbitrage_trades_total" in output
        assert "arbitrage_pnl_total" in output
        assert "arbitrage_latency_ms" in output

    def test_thread_safety(self):
        """Should be thread-safe."""
        collector = MetricsCollector()
        errors = []
        
        def worker():
            try:
                for _ in range(100):
                    collector.record_trade(profit=0.01, execution_time_ms=100)
                    collector.increment_counter("test_counter")
                    collector.record_latency("test", 50)
            except Exception as e:
                errors.append(e)
        
        threads = [threading.Thread(target=worker) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        assert len(errors) == 0
        metrics = collector.get_all_metrics()
        assert metrics["trade_metrics"]["total_trades"] == 500
        assert metrics["counters"]["test_counter"] == 500


class TestGetMetrics:
    """Tests for get_metrics function."""

    def setup_method(self):
        """Reset before each test."""
        reset_metrics()

    def test_global_instance(self):
        """Should return global instance."""
        m1 = get_metrics()
        m2 = get_metrics()
        
        assert m1 is m2

    def test_reset_metrics(self):
        """Should reset global instance."""
        m1 = get_metrics()
        m1.record_trade(profit=0.05, execution_time_ms=100)
        
        reset_metrics()
        m2 = get_metrics()
        
        metrics = m2.get_all_metrics()
        assert metrics["trade_metrics"]["total_trades"] == 0
