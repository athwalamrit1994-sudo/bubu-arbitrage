"""Unit tests for database module."""

import pytest
import os
import tempfile
from datetime import datetime
from pathlib import Path

from src.db.models import (
    Base, Trade, TradeStatus, TradeSide, Venue,
    Position, PnLSnapshot, MilestoneState,
    create_database_engine, init_database
)
from src.db.connection import get_engine, init_db, DatabaseManager


@pytest.fixture
def temp_db_path():
    """Create temporary database for testing."""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    yield path
    os.unlink(path)


@pytest.fixture
def temp_engine(temp_db_path):
    """Create engine with temporary database."""
    db_url = f"sqlite:///{temp_db_path}"
    engine = create_database_engine(db_url)
    init_database(engine)
    return engine


class TestTradeModel:
    """Tests for Trade model."""

    def test_create_trade(self, temp_engine):
        """Should create trade record."""
        from sqlalchemy.orm import sessionmaker
        Session = sessionmaker(bind=temp_engine)
        session = Session()
        
        trade = Trade(
            exchange_a=Venue.KALSHI,
            exchange_b=Venue.POLYMARKET,
            market_a="KX-TEST-001",
            market_b="pm-test-001",
            side_a=TradeSide.BUY,
            side_b=TradeSide.SELL,
            price_a=0.60,
            price_b=0.55,
            quantity=100,
            expected_profit=0.05,
            status=TradeStatus.PENDING
        )
        
        session.add(trade)
        session.commit()
        
        # Verify
        result = session.query(Trade).first()
        assert result is not None
        assert result.exchange_a == Venue.KALSHI
        assert result.expected_profit == 0.05
        
        session.close()

    def test_trade_status_enum(self):
        """Trade status should be enum."""
        assert TradeStatus.PENDING.value == "pending"
        assert TradeStatus.EXECUTED.value == "executed"

    def test_venue_enum(self):
        """Venue should be enum."""
        assert Venue.KALSHI.value == "kalshi"
        assert Venue.POLYMARKET.value == "polymarket"


class TestPositionModel:
    """Tests for Position model."""

    def test_create_position(self, temp_engine):
        """Should create position record."""
        from sqlalchemy.orm import sessionmaker
        Session = sessionmaker(bind=temp_engine)
        session = Session()
        
        position = Position(
            market_id="TEST-MARKET-001",
            exchange=Venue.KALSHI,
            side="YES",
            quantity=500,
            avg_price=0.65,
            current_price=0.68,
            unrealized_pnl=15.0
        )
        
        session.add(position)
        session.commit()
        
        result = session.query(Position).first()
        assert result is not None
        assert result.quantity == 500
        assert result.unrealized_pnl == 15.0
        
        session.close()


class TestDatabaseConnection:
    """Tests for database connection."""

    def test_get_engine_creates_engine(self, temp_db_path):
        """Should create engine."""
        # Set temporary path
        import src.db.connection as conn_module
        original = conn_module.DEFAULT_DB_PATH
        conn_module.DEFAULT_DB_PATH = Path(temp_db_path)
        
        try:
            engine = get_engine()
            assert engine is not None
        finally:
            conn_module.DEFAULT_DB_PATH = original

    def test_init_db_creates_tables(self, temp_db_path):
        """Should create tables."""
        import src.db.connection as conn_module
        original = conn_module.DEFAULT_DB_PATH
        conn_module.DEFAULT_DB_PATH = Path(temp_db_path)
        
        try:
            engine = init_db()
            # Check tables exist
            from sqlalchemy import inspect
            inspector = inspect(engine)
            tables = inspector.get_table_names()
            assert 'trades' in tables
            assert 'positions' in tables
            assert 'pnl_snapshots' in tables
        finally:
            conn_module.DEFAULT_DB_PATH = original


class TestDatabaseManager:
    """Tests for DatabaseManager context."""

    def test_context_manager_commits(self, temp_db_path):
        """Should commit on success."""
        import src.db.connection as conn_module
        conn_module.DEFAULT_DB_PATH = Path(temp_db_path)
        db_url = f"sqlite:///{temp_db_path}"
        init_db()  # Initialize first
        
        with DatabaseManager(db_url) as session:
            trade = Trade(
                exchange_a=Venue.KALSHI,
                exchange_b=Venue.POLYMARKET,
                market_a="TEST",
                market_b="TEST",
                side_a=TradeSide.BUY,
                side_b=TradeSide.SELL,
                price_a=0.5,
                price_b=0.4,
                quantity=100,
                expected_profit=0.1,
                status=TradeStatus.PENDING
            )
            session.add(trade)
        
        # Verify committed
        with DatabaseManager(db_url) as session:
            count = session.query(Trade).count()
            assert count == 1

    def test_context_manager_rollback(self, temp_db_path):
        """Should rollback on exception."""
        import src.db.connection as conn_module
        conn_module.DEFAULT_DB_PATH = Path(temp_db_path)
        db_url = f"sqlite:///{temp_db_path}"
        init_db()
        
        try:
            with DatabaseManager(db_url) as session:
                # Add valid record
                trade = Trade(
                    exchange_a=Venue.KALSHI,
                    exchange_b=Venue.POLYMARKET,
                    market_a="TEST",
                    market_b="TEST",
                    side_a=TradeSide.BUY,
                    side_b=TradeSide.SELL,
                    price_a=0.5,
                    price_b=0.4,
                    quantity=100,
                    expected_profit=0.1,
                    status=TradeStatus.PENDING
                )
                session.add(trade)
                raise ValueError("Force rollback")
        except ValueError:
            pass
        
        # Verify rolled back
        with DatabaseManager(db_url) as session:
            count = session.query(Trade).count()
            assert count == 0
