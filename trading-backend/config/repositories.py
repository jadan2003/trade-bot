"""
Repository Layer (DAO Pattern)
Data access objects for all database entities
"""
from sqlalchemy.orm import Session
from sqlalchemy import desc, and_, or_
from datetime import datetime, timedelta
from typing import List, Optional
from models.db_models import (
    Trade, Signal, EquitySnapshot, StrategyParameter,
    PerformanceMetrics, RiskConfiguration, SystemLog, Account, MarketData,
    TradeStatus, TradeType, SignalStatus, RegimeType
)


class BaseRepository:
    """Base repository with common CRUD operations"""
    
    def __init__(self, db: Session, model):
        self.db = db
        self.model = model
    
    def create(self, **kwargs):
        """Create new record"""
        obj = self.model(**kwargs)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj
    
    def get_by_id(self, id: int):
        """Get record by ID"""
        return self.db.query(self.model).filter(self.model.id == id).first()
    
    def get_all(self, skip: int = 0, limit: int = 100):
        """Get all records"""
        return self.db.query(self.model).offset(skip).limit(limit).all()
    
    def update(self, id: int, **kwargs):
        """Update record"""
        obj = self.get_by_id(id)
        if obj:
            for key, value in kwargs.items():
                setattr(obj, key, value)
            obj.updated_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(obj)
        return obj
    
    def delete(self, id: int):
        """Delete record"""
        obj = self.get_by_id(id)
        if obj:
            self.db.delete(obj)
            self.db.commit()
        return obj


class TradeRepository(BaseRepository):
    """Trade data access"""
    
    def __init__(self, db: Session):
        super().__init__(db, Trade)
    
    def get_by_ticket(self, ticket: str):
        """Get trade by ticket"""
        return self.db.query(Trade).filter(Trade.ticket == ticket).first()
    
    def get_active_trades(self, account_id: str) -> List[Trade]:
        """Get all active trades for account"""
        return self.db.query(Trade).filter(
            and_(
                Trade.account_id == account_id,
                Trade.status.in_([TradeStatus.ACTIVE, TradeStatus.PARTIAL_CLOSE])
            )
        ).all()
    
    def get_closed_trades(self, account_id: str, limit: int = 100) -> List[Trade]:
        """Get recent closed trades"""
        return self.db.query(Trade).filter(
            and_(
                Trade.account_id == account_id,
                Trade.status == TradeStatus.CLOSED
            )
        ).order_by(desc(Trade.exit_time)).limit(limit).all()
    
    def get_trades_by_symbol(self, symbol: str, account_id: str, limit: int = 50) -> List[Trade]:
        """Get trades for specific symbol"""
        return self.db.query(Trade).filter(
            and_(
                Trade.symbol == symbol,
                Trade.account_id == account_id
            )
        ).order_by(desc(Trade.entry_time)).limit(limit).all()
    
    def get_trades_by_strategy(self, strategy: str, account_id: str) -> List[Trade]:
        """Get trades by strategy name"""
        return self.db.query(Trade).filter(
            and_(
                Trade.strategy == strategy,
                Trade.account_id == account_id
            )
        ).all()
    
    def get_trades_by_timeframe(self, account_id: str, hours: int = 24) -> List[Trade]:
        """Get trades from last N hours"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return self.db.query(Trade).filter(
            and_(
                Trade.account_id == account_id,
                Trade.entry_time >= cutoff
            )
        ).all()
    
    def get_account_trades(self, account_id: str, skip: int = 0, limit: int = 100) -> List[Trade]:
        """Get all trades for account"""
        return self.db.query(Trade).filter(
            Trade.account_id == account_id
        ).order_by(desc(Trade.entry_time)).offset(skip).limit(limit).all()
    
    def count_trades_by_status(self, account_id: str):
        """Count trades by status"""
        statuses = [TradeStatus.ACTIVE, TradeStatus.CLOSED, TradeStatus.CANCELLED, TradeStatus.FAILED]
        counts = {}
        for status in statuses:
            counts[status.value] = self.db.query(Trade).filter(
                and_(Trade.account_id == account_id, Trade.status == status)
            ).count()
        return counts


class SignalRepository(BaseRepository):
    """Signal data access"""
    
    def __init__(self, db: Session):
        super().__init__(db, Signal)
    
    def get_active_signals(self, account_id: str) -> List[Signal]:
        """Get all active signals"""
        return self.db.query(Signal).filter(
            and_(
                Signal.account_id == account_id,
                Signal.status == SignalStatus.ACTIVE
            )
        ).order_by(desc(Signal.generated_at)).all()
    
    def get_signals_by_symbol(self, symbol: str, account_id: str, limit: int = 50) -> List[Signal]:
        """Get signals for symbol"""
        return self.db.query(Signal).filter(
            and_(
                Signal.symbol == symbol,
                Signal.account_id == account_id
            )
        ).order_by(desc(Signal.generated_at)).limit(limit).all()
    
    def get_high_confluence_signals(self, account_id: str, min_score: float = 70.0) -> List[Signal]:
        """Get signals above confidence threshold"""
        return self.db.query(Signal).filter(
            and_(
                Signal.account_id == account_id,
                Signal.total_score >= min_score,
                Signal.status == SignalStatus.ACTIVE
            )
        ).all()
    
    def get_recent_signals(self, account_id: str, hours: int = 1) -> List[Signal]:
        """Get signals from last N hours"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return self.db.query(Signal).filter(
            and_(
                Signal.account_id == account_id,
                Signal.generated_at >= cutoff
            )
        ).all()
    
    def expire_old_signals(self, account_id: str):
        """Mark expired signals as expired"""
        expired = self.db.query(Signal).filter(
            and_(
                Signal.account_id == account_id,
                Signal.status == SignalStatus.ACTIVE,
                Signal.expiry_time < datetime.utcnow()
            )
        ).all()
        
        for signal in expired:
            signal.status = SignalStatus.EXPIRED
        
        self.db.commit()
        return len(expired)


class EquitySnapshotRepository(BaseRepository):
    """Equity snapshot data access"""
    
    def __init__(self, db: Session):
        super().__init__(db, EquitySnapshot)
    
    def get_equity_curve(self, account_id: str, days: int = 30) -> List[EquitySnapshot]:
        """Get equity curve for account"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        return self.db.query(EquitySnapshot).filter(
            and_(
                EquitySnapshot.account_id == account_id,
                EquitySnapshot.timestamp >= cutoff
            )
        ).order_by(EquitySnapshot.timestamp).all()
    
    def get_latest_snapshot(self, account_id: str) -> Optional[EquitySnapshot]:
        """Get most recent equity snapshot"""
        return self.db.query(EquitySnapshot).filter(
            EquitySnapshot.account_id == account_id
        ).order_by(desc(EquitySnapshot.timestamp)).first()


class PerformanceMetricsRepository(BaseRepository):
    """Performance metrics data access"""
    
    def __init__(self, db: Session):
        super().__init__(db, PerformanceMetrics)
    
    def get_monthly_metrics(self, account_id: str, months: int = 6) -> List[PerformanceMetrics]:
        """Get monthly performance metrics"""
        return self.db.query(PerformanceMetrics).filter(
            and_(
                PerformanceMetrics.account_id == account_id,
                PerformanceMetrics.period == "monthly"
            )
        ).order_by(desc(PerformanceMetrics.date)).limit(months).all()
    
    def get_daily_metrics(self, account_id: str, days: int = 30) -> List[PerformanceMetrics]:
        """Get daily performance metrics"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        return self.db.query(PerformanceMetrics).filter(
            and_(
                PerformanceMetrics.account_id == account_id,
                PerformanceMetrics.period == "daily",
                PerformanceMetrics.date >= cutoff
            )
        ).order_by(PerformanceMetrics.date).all()
    
    def get_latest_metrics(self, account_id: str) -> Optional[PerformanceMetrics]:
        """Get most recent performance metrics"""
        return self.db.query(PerformanceMetrics).filter(
            PerformanceMetrics.account_id == account_id
        ).order_by(desc(PerformanceMetrics.date)).first()


class StrategyParameterRepository(BaseRepository):
    """Strategy parameters data access"""
    
    def __init__(self, db: Session):
        super().__init__(db, StrategyParameter)
    
    def get_active_strategies(self, account_id: str) -> List[StrategyParameter]:
        """Get all active strategies for account"""
        return self.db.query(StrategyParameter).filter(
            and_(
                StrategyParameter.account_id == account_id,
                StrategyParameter.is_active == True
            )
        ).all()
    
    def get_by_name(self, account_id: str, strategy_name: str) -> Optional[StrategyParameter]:
        """Get strategy by name"""
        return self.db.query(StrategyParameter).filter(
            and_(
                StrategyParameter.account_id == account_id,
                StrategyParameter.strategy_name == strategy_name
            )
        ).first()


class RiskConfigurationRepository(BaseRepository):
    """Risk configuration data access"""
    
    def __init__(self, db: Session):
        super().__init__(db, RiskConfiguration)
    
    def get_by_account(self, account_id: str) -> Optional[RiskConfiguration]:
        """Get risk config for account"""
        return self.db.query(RiskConfiguration).filter(
            RiskConfiguration.account_id == account_id
        ).first()
    
    def is_trading_paused(self, account_id: str) -> bool:
        """Check if trading is paused"""
        config = self.get_by_account(account_id)
        if config and config.is_trading_paused:
            if config.pause_until and config.pause_until > datetime.utcnow():
                return True
        return False


class SystemLogRepository(BaseRepository):
    """System logs data access"""
    
    def __init__(self, db: Session):
        super().__init__(db, SystemLog)
    
    def get_recent_logs(self, account_id: str, hours: int = 24, limit: int = 100) -> List[SystemLog]:
        """Get recent logs"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return self.db.query(SystemLog).filter(
            and_(
                SystemLog.account_id == account_id,
                SystemLog.created_at >= cutoff
            )
        ).order_by(desc(SystemLog.created_at)).limit(limit).all()
    
    def get_error_logs(self, account_id: str, hours: int = 24) -> List[SystemLog]:
        """Get error logs"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return self.db.query(SystemLog).filter(
            and_(
                SystemLog.account_id == account_id,
                SystemLog.log_level.in_(["ERROR", "CRITICAL"]),
                SystemLog.created_at >= cutoff
            )
        ).all()


class MarketDataRepository(BaseRepository):
    """Market data access"""
    
    def __init__(self, db: Session):
        super().__init__(db, MarketData)
    
    def get_latest_candle(self, symbol: str, timeframe: str) -> Optional[MarketData]:
        """Get latest candle for symbol/timeframe"""
        return self.db.query(MarketData).filter(
            and_(
                MarketData.symbol == symbol,
                MarketData.timeframe == timeframe
            )
        ).order_by(desc(MarketData.timestamp)).first()
    
    def get_candles(self, symbol: str, timeframe: str, limit: int = 100) -> List[MarketData]:
        """Get recent candles"""
        return self.db.query(MarketData).filter(
            and_(
                MarketData.symbol == symbol,
                MarketData.timeframe == timeframe
            )
        ).order_by(desc(MarketData.timestamp)).limit(limit).all()


class AccountRepository(BaseRepository):
    """Account data access"""
    
    def __init__(self, db: Session):
        super().__init__(db, Account)
    
    def get_by_account_id(self, account_id: str) -> Optional[Account]:
        """Get account by ID"""
        return self.db.query(Account).filter(Account.account_id == account_id).first()
    
    def get_active_accounts(self) -> List[Account]:
        """Get all active accounts"""
        return self.db.query(Account).filter(Account.is_active == True).all()
