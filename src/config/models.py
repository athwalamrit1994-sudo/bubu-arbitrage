"""Pydantic v2 configuration models for Arbitrage System."""

from typing import List, Optional, Dict, Any
from pathlib import Path
from enum import Enum

from pydantic import BaseModel, Field, validator, ConfigDict


class Environment(str, Enum):
    """Deployment environments."""
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TESTING = "testing"


class LogLevel(str, Enum):
    """Logging levels."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class CircuitBreakerConfig(BaseModel):
    """Circuit breaker configuration."""
    model_config = ConfigDict(extra='forbid')
    
    max_drawdown: float = Field(0.05, ge=0, le=1, description="Max portfolio drawdown")
    max_latency_ms: int = Field(500, ge=100, description="Max allowed latency")
    max_consecutive_loss: int = Field(3, ge=1, description="Max consecutive losses")
    max_exposure: float = Field(10000.0, ge=0, description="Max position exposure")
    max_daily_loss: float = Field(5000.0, ge=0, description="Max daily loss")
    
    @validator('max_drawdown', 'max_exposure', 'max_daily_loss')
    def validate_positive(cls, v):
        if v < 0:
            raise ValueError('Value must be positive')
        return v


class RiskLimitsConfig(BaseModel):
    """Risk limits configuration."""
    model_config = ConfigDict(extra='forbid')
    
    max_position_size: float = Field(1000.0, gt=0)
    max_daily_loss: float = Field(100.0, gt=0)
    max_trades_per_hour: int = Field(10, ge=1)
    max_exposure_per_market: float = Field(500.0, gt=0)


class ProfitThresholdConfig(BaseModel):
    """Profit threshold configuration."""
    model_config = ConfigDict(extra='forbid')
    
    min_net_spread: float = Field(0.005, ge=0, description="Minimum net spread")
    min_trades_per_hour: int = Field(1, ge=0, description="Minimum trades per hour")
    max_fee_pct: float = Field(0.01, ge=0, le=1, description="Max fee percentage")
    
    @validator('min_net_spread', 'max_fee_pct')
    def validate_percentages(cls, v, values, **kwargs):
        if v < 0 or v > 1:
            raise ValueError('Percentage must be between 0 and 1')
        return v


class ApiCredentials(BaseModel):
    """API credentials model."""
    model_config = ConfigDict(extra='forbid')
    
    kalshi_api_key: Optional[str] = None
    kalshi_private_key_path: Optional[Path] = None
    polymarket_api_key: Optional[str] = None
    polymarket_private_key: Optional[str] = None


class ExchangeConfig(BaseModel):
    """Exchange-specific configuration."""
    model_config = ConfigDict(extra='forbid')
    
    enabled: bool = Field(True)
    base_url: str = Field(..., min_length=1)
    timeout_seconds: int = Field(30, ge=1)
    rate_limit_per_minute: int = Field(60, ge=1)
    retry_attempts: int = Field(3, ge=0)
    api_keys: Optional[ApiCredentials] = Field(None)


class LoggingConfig(BaseModel):
    """Logging configuration."""
    model_config = ConfigDict(extra='forbid')
    
    level: LogLevel = Field(LogLevel.INFO)
    file: Optional[Path] = Field(None)
    format: str = Field("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    rotation: bool = Field(True)
    max_bytes: int = Field(10_000_000, ge=1000)  # 10MB
    backup_count: int = Field(5, ge=1)


class MonitoringConfig(BaseModel):
    """Monitoring configuration."""
    model_config = ConfigDict(extra='forbid')
    
    metrics_interval_s: int = Field(60, ge=1)
    alert_on_circuit_breaker: bool = Field(True)
    max_latency_threshold_ms: int = Field(200, ge=1)
    prometheus_enabled: bool = Field(False)
    prometheus_port: int = Field(9090, ge=1024, le=65535)


class DatabaseConfig(BaseModel):
    """Database configuration."""
    model_config = ConfigDict(extra='forbid')
    
    url: str = Field("sqlite:///arbitrage.db")
    echo: bool = Field(False)
    pool_size: int = Field(5, ge=1)
    max_overflow: int = Field(10, ge=0)


class TradingConfig(BaseModel):
    """Trading behavior configuration."""
    model_config = ConfigDict(extra='forbid')
    
    poll_interval_ms: int = Field(1000, ge=100)
    max_concurrent_trades: int = Field(5, ge=1)
    execution_timeout_s: int = Field(30, ge=1)
    restart_delay_s: int = Field(5, ge=1)
    dry_run: bool = Field(True, description="Dry run mode (no real trades)")
    min_profit_threshold: float = Field(0.02, ge=0)
    max_slippage: float = Field(0.01, ge=0)


class AppConfig(BaseModel):
    """Main application configuration."""
    model_config = ConfigDict(extra='forbid')
    
    env: str = Field("development", pattern="^(development|staging|production|testing)$")
    version: str = Field("2.0.0")
    
    # Sub-configs
    trading: TradingConfig = Field(default_factory=TradingConfig)
    circuit_breaker: CircuitBreakerConfig = Field(default_factory=CircuitBreakerConfig)
    risk_limits: RiskLimitsConfig = Field(default_factory=RiskLimitsConfig)
    profit_threshold: ProfitThresholdConfig = Field(default_factory=ProfitThresholdConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    monitoring: MonitoringConfig = Field(default_factory=MonitoringConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    
    # Exchange configs
    exchanges: Dict[str, ExchangeConfig] = Field(default_factory=dict)
    
    @validator('env', pre=True)
    def validate_environment(cls, v):
        if isinstance(v, str):
            return v.lower()
        return v
    
    def get_exchange_config(self, exchange_name: str) -> Optional[ExchangeConfig]:
        """Get config for specific exchange."""
        return self.exchanges.get(exchange_name)
    
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.env == "production"
    
    def is_dry_run(self) -> bool:
        """Check if in dry-run mode."""
        return self.trading.dry_run
