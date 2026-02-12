from sqlalchemy import Column, String, Float, Integer, Boolean, Text
from .base import BaseModel


class RiskConfig(BaseModel):
    """Risk management configuration"""
    __tablename__ = "risk_configs"
    
    account_id = Column(String(50), unique=True, nullable=False, index=True)
    
    # Position Sizing
    risk_per_trade = Column(Float, default=1.0)  # % of account
    max_position_size = Column(Float, default=2.0)  # % of account
    min_rr_ratio = Column(Float, default=1.5)  # Minimum Risk/Reward
    
    # Daily & Drawdown Controls
    max_daily_loss_usd = Column(Float, nullable=True)  # USD amount
    max_daily_loss_percent = Column(Float, default=5.0)  # % of account
    max_drawdown_percent = Column(Float, default=10.0)  # Max drawdown allowed
    
    # Trade Limits
    max_open_trades = Column(Integer, default=3)
    max_daily_trades = Column(Integer, default=10)
    consecutive_loss_limit = Column(Integer, default=3)  # Stop after N losses
    
    # Spread & Slippage Filtering
    max_spread_pip = Column(Float, default=2.0)
    max_slippage_pip = Column(Float, default=5.0)
    
    # Session Filtering
    allowed_sessions = Column(String(200), default="London,NY")  # Comma-separated
    disable_london_open = Column(Boolean, default=False)
    disable_ny_open = Column(Boolean, default=False)
    disable_asian = Column(Boolean, default=False)
    
    # Time-Based Restrictions
    trading_enabled = Column(Boolean, default=True)
    no_trading_before_news = Column(Boolean, default=True)
    news_buffer_minutes = Column(Integer, default=30)
    
    # Volatility Control
    max_volatility_atr = Column(Float, nullable=True)
    skip_high_volatility = Column(Boolean, default=True)
    
    # Break-even Settings
    breakeven_activation_percent = Column(Float, default=50.0)  # Activate at 50% of RR
    breakeven_step_pips = Column(Float, default=10.0)
    
    # Trailing Stop Settings
    trailing_stop_activation_percent = Column(Float, default=75.0)  # Activate at 75% profit
    trailing_stop_distance_pip = Column(Float, default=20.0)
    
    # Risk Adjustment After Losses
    adaptive_risk_reduction = Column(Boolean, default=True)
    risk_reduction_after_losses = Column(Integer, default=2)  # Reduce after 2 consecutive losses
    risk_reduction_percent = Column(Float, default=50.0)  # Reduce by 50%
    
    # Recovery Mode
    recovery_mode_enabled = Column(Boolean, default=False)
    recovery_mode_target_percent = Column(Float, default=2.0)  # Target 2% daily gain to recover
    
    notes = Column(Text, nullable=True)
