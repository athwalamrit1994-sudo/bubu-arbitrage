"""Risk Management v2 for Arbitrage System."""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum, auto
from typing import Dict, List, Optional, Tuple, Any
from collections import deque


class RiskLevel(Enum):
    """Risk severity levels."""
    LOW = auto()
    MEDIUM = auto()
    HIGH = auto()
    CRITICAL = auto()


class RiskEventType(Enum):
    """Types of risk events."""
    POSITION_SIZE_LIMIT = auto()
    DAILY_LOSS_LIMIT = auto()
    CONCENTRATION_RISK = auto()
    DRAWDOWN = auto()
    LATENCY_SPIKE = auto()
    ERROR_RATE = auto()
    UNFILLED_ORDER = auto()
    STALE_DATA = auto()


@dataclass
class RiskEvent:
    """Risk event record."""
    timestamp: datetime
    event_type: RiskEventType
    level: RiskLevel
    message: str
    data: Dict[str, Any] = field(default_factory=dict)
    acknowledged: bool = False
    auto_resolved: bool = False


@dataclass
class RiskLimits:
    """Risk limits configuration."""
    max_position_size: Decimal = Decimal("10000")
    max_daily_loss: Decimal = Decimal("500")
    max_drawdown_pct: Decimal = Decimal("0.05")
    max_concentration_pct: Decimal = Decimal("0.50")
    max_latency_ms: int = 500
    max_error_rate: float = 0.10
    max_unfilled_order_age_sec: int = 30
    max_stale_data_ms: int = 1000


@dataclass
class Position:
    """Current position."""
    market: str
    exchange: str
    side: str
    size: Decimal
    entry_price: Decimal
    current_price: Decimal
    unrealized_pnl: Decimal
    timestamp: datetime


class RiskManager:
    """Comprehensive risk management system."""
    
    def __init__(self, limits: Optional[RiskLimits] = None):
        self.limits = limits or RiskLimits()
        self.logger = logging.getLogger("risk_manager")
        
        self._positions: Dict[str, Position] = {}
        self._daily_pnl: Decimal = Decimal("0")
        self._trades_today: int = 0
        self._daily_loss: Decimal = Decimal("0")
        self._peak_capital: Decimal = Decimal("0")
        self._current_capital: Decimal = Decimal("0")
        
        self._events: deque = deque(maxlen=1000)
        self._active_alerts: Dict[RiskEventType, RiskEvent] = {}
        
        self._trade_history: deque = deque(maxlen=1000)
        self._latency_history: deque = deque(maxlen=100)
        self._error_count: int = 0
        self._trade_count: int = 0
        
        self._limit_breach_handlers: List[Callable[..., None]] = []
        self._can_trade_handlers: List[Callable[..., bool]] = []
        
        self._trading_enabled = True
        self._last_reset: datetime = datetime.utcnow()
    
    def reset_daily_stats(self) -> None:
        """Reset daily statistics."""
        now = datetime.utcnow()
        if now.date() != self._last_reset.date():
            self._daily_pnl = Decimal("0")
            self._trades_today = 0
            self._daily_loss = Decimal("0")
            self._last_reset = now
            self.logger.info("Daily stats reset")
    
    def update_position(self, market: str, exchange: str, side: str, 
                       size: Decimal, entry_price: Decimal, current_price: Decimal) -> None:
        """Update or create position."""
        unrealized = (current_price - entry_price) * size if side == "long" else \
                     (entry_price - current_price) * size
        
        position = Position(
            market=market,
            exchange=exchange,
            side=side,
            size=size,
            entry_price=entry_price,
            current_price=current_price,
            unrealized_pnl=unrealized,
            timestamp=datetime.utcnow()
        )
        
        key = f"{exchange}:{market}"
        self._positions[key] = position
        
        if size > self.limits.max_position_size:
            self._trigger_event(
                RiskEventType.POSITION_SIZE_LIMIT,
                RiskLevel.HIGH,
                f"Position size {size} exceeds limit {self.limits.max_position_size}",
                {"position_key": key, "size": float(size)}
            )
    
    def close_position(self, market: str, exchange: str, 
                      exit_price: Decimal, realized_pnl: Decimal) -> None:
        """Close a position."""
        key = f"{exchange}:{market}"
        if key in self._positions:
            del self._positions[key]
        
        self._daily_pnl += realized_pnl
        if realized_pnl < 0:
            self._daily_loss += abs(realized_pnl)
            
            if self._daily_loss >= self.limits.max_daily_loss:
                self._trigger_event(
                    RiskEventType.DAILY_LOSS_LIMIT,
                    RiskLevel.CRITICAL,
                    f"Daily loss {self._daily_loss} exceeds limit {self.limits.max_daily_loss}",
                    {"daily_loss": float(self._daily_loss)}
                )
                self._trading_enabled = False
    
    def record_trade(self, pnl: Decimal, latency_ms: int, success: bool) -> None:
        """Record trade outcome."""
        self._trades_today += 1
        self._trade_count += 1
        
        trade_data = {
            "timestamp": datetime.utcnow(),
            "pnl": float(pnl),
            "latency_ms": latency_ms,
            "success": success
        }
        self._trade_history.append(trade_data)
        
        if not success:
            self._error_count += 1
            
        self._latency_history.append(latency_ms)
        
        if self._trade_count > 10:
            error_rate = self._error_count / self._trade_count
            if error_rate > self.limits.max_error_rate:
                self._trigger_event(
                    RiskEventType.ERROR_RATE,
                    RiskLevel.HIGH,
                    f"Error rate {error_rate:.2%} exceeds limit {self.limits.max_error_rate:.2%}",
                    {"error_rate": error_rate}
                )
        
        if latency_ms > self.limits.max_latency_ms:
            self._trigger_event(
                RiskEventType.LATENCY_SPIKE,
                RiskLevel.MEDIUM,
                f"Latency {latency_ms}ms exceeds limit {self.limits.max_latency_ms}ms",
                {"latency_ms": latency_ms}
            )
    
    def check_drawdown(self) -> Optional[RiskLevel]:
        """Check if drawdown exceeds limits."""
        if self._current_capital > self._peak_capital:
            self._peak_capital = self._current_capital
            return None
        
        if self._peak_capital > 0:
            drawdown = (self._peak_capital - self._current_capital) / self._peak_capital
            
            if drawdown >= self.limits.max_drawdown_pct:
                self._trigger_event(
                    RiskEventType.DRAWDOWN,
                    RiskLevel.CRITICAL,
                    f"Drawdown {drawdown:.2%} exceeds limit {self.limits.max_drawdown_pct:.2%}",
                    {"drawdown": float(drawdown)}
                )
                self._trading_enabled = False
                return RiskLevel.CRITICAL
            elif drawdown > self.limits.max_drawdown_pct * Decimal("0.7"):
                return RiskLevel.HIGH
            elif drawdown > self.limits.max_drawdown_pct * Decimal("0.5"):
                return RiskLevel.MEDIUM
        
        return None
    
    def check_concentration(self) -> Optional[RiskLevel]:
        """Check position concentration."""
        total_exposure = sum(p.size for p in self._positions.values())
        
        if total_exposure == 0:
            return None
        
        for key, position in self._positions.items():
            concentration = position.size / total_exposure
            if concentration > self.limits.max_concentration_pct:
                self._trigger_event(
                    RiskEventType.CONCENTRATION_RISK,
                    RiskLevel.HIGH,
                    f"Concentration in {key} is {concentration:.2%}",
                    {"concentration": float(concentration), "market": key}
                )
                return RiskLevel.HIGH
        
        return None
    
    def _trigger_event(self, event_type: RiskEventType, level: RiskLevel, 
                      message: str, data: Dict[str, Any]) -> None:
        """Trigger a risk event."""
        event = RiskEvent(
            timestamp=datetime.utcnow(),
            event_type=event_type,
            level=level,
            message=message,
            data=data
        )
        
        self._events.append(event)
        self._active_alerts[event_type] = event
        
        self.logger.warning(f"RISK [{level.name}]: {message}")
        
        for handler in self._limit_breach_handlers:
            try:
                handler(event)
            except Exception as e:
                self.logger.error(f"Risk handler error: {e}")
    
    def can_execute(self, market: str, exchange: str, size: Decimal) -> Tuple[bool, str]:
        """Check if trade can be executed."""
        if not self._trading_enabled:
            return False, "Trading disabled"
        
        self.reset_daily_stats()
        
        if self.check_drawdown() == RiskLevel.CRITICAL:
            return False, "Max drawdown exceeded"
        
        if size > self.limits.max_position_size:
            return False, f"Position size {size} exceeds limit"
        
        if self._daily_loss >= self.limits.max_daily_loss:
            return False, "Daily loss limit reached"
        
        if self.check_concentration() == RiskLevel.HIGH:
            return False, "Concentration limit exceeded"
        
        for handler in self._can_trade_handlers:
            if not handler():
                return False, "External check failed"
        
        return True, "OK"
    
    def enable_trading(self) -> None:
        """Re-enable trading after manual review."""
        self._trading_enabled = True
        self.logger.info("Trading re-enabled")
    
    def disable_trading(self, reason: str) -> None:
        """Disable trading."""
        self._trading_enabled = False
        self.logger.warning(f"Trading disabled: {reason}")
    
    def get_active_alerts(self) -> List[RiskEvent]:
        """Get all active (unacknowledged) alerts."""
        return [e for e in self._active_alerts.values() if not e.acknowledged]
    
    def get_risk_report(self) -> Dict[str, Any]:
        """Generate comprehensive risk report."""
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "trading_enabled": self._trading_enabled,
            "positions": len(self._positions),
            "daily_pnl": float(self._daily_pnl),
            "daily_loss": float(self._daily_loss),
            "drawdown_pct": float(self._daily_loss / self._peak_capital) if self._peak_capital > 0 else 0,
            "active_alerts": len(self.get_active_alerts()),
            "trades_today": self._trades_today,
            "avg_latency_ms": sum(self._latency_history) / len(self._latency_history) if self._latency_history else 0,
            "error_rate": self._error_count / max(self._trade_count, 1)
        }


class CircuitBreaker:
    """Circuit breaker for trading protection."""
    
    def __init__(self, max_failures: int = 3, cooldown_seconds: int = 60):
        self.max_failures = max_failures
        self.cooldown_seconds = cooldown_seconds
        self.failure_count = 0
        self.last_failure: Optional[datetime] = None
        self.is_open = False
    
    def record_success(self) -> None:
        """Record successful operation."""
        if self.failure_count > 0:
            self.failure_count = max(0, self.failure_count - 1)
    
    def record_failure(self) -> bool:
        """Record failure. Returns True if circuit opened."""
        self.failure_count += 1
        self.last_failure = datetime.utcnow()
        
        if self.failure_count >= self.max_failures:
            self.is_open = True
            return True
        return False
    
    def can_execute(self) -> bool:
        """Check if execution allowed."""
        if not self.is_open:
            return True
        
        if self.last_failure:
            elapsed = (datetime.utcnow() - self.last_failure).total_seconds()
            if elapsed >= self.cooldown_seconds:
                self.reset()
                return True
        
        return False
    
    def reset(self) -> None:
        """Reset circuit breaker."""
        self.failure_count = 0
        self.last_failure = None
        self.is_open = False
    
    def get_status(self) -> Dict[str, Any]:
        """Get circuit breaker status."""
        return {
            "is_open": self.is_open,
            "failure_count": self.failure_count,
            "last_failure": self.last_failure.isoformat() if self.last_failure else None,
            "can_execute": self.can_execute()
        }
