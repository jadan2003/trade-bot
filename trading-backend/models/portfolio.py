from sqlalchemy import Column, String, Float, Integer, DateTime, Boolean
from datetime import datetime
from .base import BaseModel


class Portfolio(BaseModel):
    """Portfolio/Account tracking"""
    __tablename__ = "portfolios"
    
    account_id = Column(String(50), unique=True, nullable=False, index=True)
    account_name = Column(String(100), nullable=False)
    
    # Account Status
    balance = Column(Float, nullable=False)
    equity = Column(Float, nullable=False)
    margin_used = Column(Float, default=0.0)
    margin_free = Column(Float, nullable=False)
    margin_level = Column(Float, nullable=False)
    
    # Performance Metrics
    daily_pnl = Column(Float, default=0.0)
    daily_pnl_percent = Column(Float, default=0.0)
    monthly_pnl = Column(Float, default=0.0)
    monthly_pnl_percent = Column(Float, default=0.0)
    total_pnl = Column(Float, default=0.0)
    
    # Trade Statistics
    open_positions = Column(Integer, default=0)
    total_trades = Column(Integer, default=0)
    winning_trades = Column(Integer, default=0)
    losing_trades = Column(Integer, default=0)
    win_rate = Column(Float, default=0.0)
    
    # Risk Metrics
    consecutive_wins = Column(Integer, default=0)
    consecutive_losses = Column(Integer, default=0)
    max_consecutive_losses = Column(Integer, default=0)
    drawdown_current = Column(Float, default=0.0)
    max_drawdown = Column(Float, default=0.0)
    
    # Advanced Metrics
    profit_factor = Column(Float, default=0.0)  # Gross profit / Gross loss
    expectancy = Column(Float, default=0.0)  # Average profit per trade
    sharpe_ratio = Column(Float, default=0.0)
    recovery_factor = Column(Float, default=0.0)  # Total profit / Max drawdown
    average_rr = Column(Float, default=0.0)
    
    # Daily Tracking
    daily_loss_today = Column(Float, default=0.0)
    trades_today = Column(Integer, default=0)
    last_trade_time = Column(DateTime, nullable=True)
    
    # Status
    trading_active = Column(Boolean, default=True)
    paused_reason = Column(String(200), nullable=True)
    
    last_sync = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
