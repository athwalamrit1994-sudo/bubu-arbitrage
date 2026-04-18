"""Database models for Arbitrage System v2.0."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Boolean,
    ForeignKey, Enum, create_engine, UniqueConstraint
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
import enum

Base = declarative_base()


class TradeStatus(enum.Enum):
    """Trade execution status."""
    PENDING = "pending"
    EXECUTED = "executed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TradeSide(enum.Enum):
    """Trade side."""
    BUY = "buy"
    SELL = "sell"


class Venue(enum.Enum):
    """Exchange venues."""
    KALSHI = "kalshi"
    POLYMARKET = "polymarket"
    PREDICTIT = "predictit"
    BETFAIR = "betfair"


class Trade(Base):
    """Trade execution record."""
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Exchanges
    exchange_a = Column(Enum(Venue), nullable=False)
    exchange_b = Column(Enum(Venue), nullable=False)
    
    # Markets
    market_a = Column(String(255), nullable=False)
    market_b = Column(String(255), nullable=False)
    
    # Trade details
    side_a = Column(Enum(TradeSide), nullable=False)
    side_b = Column(Enum(TradeSide), nullable=False)
    
    # Prices
    price_a = Column(Float, nullable=False)
    price_b = Column(Float, nullable=False)
    
    # Quantity
    quantity = Column(Integer, nullable=False)
    
    # Profit
    expected_profit = Column(Float, nullable=False)
    actual_profit = Column(Float, nullable=True)
    fees = Column(Float, default=0.0)
    
    # Status
    status = Column(Enum(TradeStatus), default=TradeStatus.PENDING, nullable=False)
    
    # Execution metrics
    execution_time_ms = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=True)
    
    # Order IDs from exchanges
    order_id_a = Column(String(255), nullable=True)
    order_id_b = Column(String(255), nullable=True)
    
    # Additional data
    metadata_json = Column(String(1000), nullable=True)
    
    # Indexes
    __table_args__ = (
        UniqueConstraint('order_id_a', 'order_id_b', name='uq_order_ids'),
    )

    def __repr__(self):
        return f"<Trade(id={self.id}, {self.exchange_a.value}→{self.exchange_b.value}, profit={self.actual_profit})>"


class Position(Base):
    """Current position tracking."""
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True)
    
    # Market identification
    market_id = Column(String(255), nullable=False)
    exchange = Column(Enum(Venue), nullable=False)
    
    # Position details
    side = Column(String(10), nullable=False)  # YES/NO for prediction markets
    quantity = Column(Integer, nullable=False, default=0)
    avg_price = Column(Float, nullable=False, default=0.0)
    
    # Current value
    current_price = Column(Float, nullable=True)
    unrealized_pnl = Column(Float, nullable=True)
    
    # Timestamps
    opened_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Unique constraint per market+exchange+side
    __table_args__ = (
        UniqueConstraint('market_id', 'exchange', 'side', name='uq_position'),
    )

    def __repr__(self):
        return f"<Position({self.market_id}, {self.exchange.value}, qty={self.quantity})>"


class PnLSnapshot(Base):
    """Profit/Loss snapshot over time."""
    __tablename__ = "pnl_snapshots"

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Overall PnL
    total_realized_pnl = Column(Float, default=0.0)
    total_unrealized_pnl = Column(Float, default=0.0)
    total_fees = Column(Float, default=0.0)
    net_pnl = Column(Float, default=0.0)
    
    # Daily metrics
    daily_trades = Column(Integer, default=0)
    daily_volume = Column(Float, default=0.0)
    daily_pnl = Column(Float, default=0.0)
    
    # Win/loss stats
    winning_trades = Column(Integer, default=0)
    losing_trades = Column(Integer, default=0)
    win_rate = Column(Float, default=0.0)


class MilestoneState(Base):
    """v2.0 milestone tracking in database."""
    __tablename__ = "milestones"

    id = Column(Integer, primary_key=True)
    milestone_id = Column(String(50), unique=True, nullable=False)  # M001, M002, etc.
    name = Column(String(255), nullable=False)
    
    # Status
    status = Column(String(50), default="pending")  # pending|running|complete|failed|blocked
    
    # Timestamps
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Dependencies
    depends_on = Column(String(500), nullable=True)  # JSON array of milestone IDs
    
    # Results
    review_verdict = Column(String(50), nullable=True)  # PASS|FAIL
    tests_summary = Column(String(255), nullable=True)
    
    # Tracking
    files_modified = Column(String(2000), nullable=True)  # JSON array
    checkpoint_path = Column(String(500), nullable=True)
    notes = Column(String(1000), nullable=True)


# Database engine factory
def create_database_engine(db_url: Optional[str] = None):
    """Create database engine."""
    if db_url is None:
        # Default to SQLite for development
        db_url = "sqlite:///arbitrage.db"
    
    return create_engine(db_url, echo=False)


def init_database(engine):
    """Initialize database tables."""
    Base.metadata.create_all(engine)


def get_session_factory(engine):
    """Get session factory bound to engine."""
    return sessionmaker(bind=engine)
