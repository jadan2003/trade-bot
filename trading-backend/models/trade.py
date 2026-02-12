from sqlalchemy import Column, String, Float, Integer, Enum, DateTime, Boolean
from datetime import datetime
import enum
from .base import BaseModel


class TradeStatus(str, enum.Enum):
    """Trade lifecycle states"""
    PENDING = "pending"          # Awaiting execution
    FILLED = "filled"            # Order filled
    ACTIVE = "active"            # Position open
    PARTIAL_CLOSE = "partial_close"  # Partially closed
    CLOSED = "closed"            # Position closed
    CANCELLED = "cancelled"      # Order cancelled
    FAILED = "failed"            # Execution failed


class TradeType(str, enum.Enum):
    BUY = "BUY"
    SELL = "SELL"


class Trade(BaseModel):
    """Trade model with full lifecycle tracking"""
    __tablename__ = "trades"
    
    # Trade Identification
    ticket = Column(String(50), unique=True, nullable=False, index=True)
    pair = Column(String(20), nullable=False, index=True)
    trade_type = Column(Enum(TradeType), nullable=False)
    status = Column(Enum(TradeStatus), default=TradeStatus.PENDING, index=True)
    
    # Entry Details
    entry_price = Column(Float, nullable=False)
    entry_time = Column(DateTime, nullable=True)
    
    # Position Management
    lot_size = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    take_profit = Column(Float, nullable=False)
    current_price = Column(Float, nullable=True)
    
    # Trailing Stop
    trailing_stop_enabled = Column(Boolean, default=False)
    trailing_stop_distance = Column(Float, nullable=True)
    trailing_stop_price = Column(Float, nullable=True)
    
    # Risk/Reward
    initial_rr = Column(Float, nullable=False)  # Risk/Reward ratio
    pnl = Column(Float, default=0.0)
    pnl_percent = Column(Float, default=0.0)
    
    # Execution
    strategy = Column(String(100), nullable=False)
    signal_strength = Column(Float, nullable=True)  # 0-100 confidence
    
    # Exit Details
    exit_price = Column(Float, nullable=True)
    exit_time = Column(DateTime, nullable=True)
    close_reason = Column(String(50), nullable=True)  # TP, SL, manual, etc.
    
    # Partial Closes
    partial_close_count = Column(Integer, default=0)
    total_close_amount = Column(Float, default=0.0)
    
    # Break-even Management
    breakeven_activated = Column(Boolean, default=False)
    breakeven_activation_time = Column(DateTime, nullable=True)
    
    # Commission & Costs
    spread = Column(Float, nullable=False)
    commission = Column(Float, default=0.0)
    slippage = Column(Float, default=0.0)
    
    # Notes
    notes = Column(String(500), nullable=True)
    
    def calculate_pnl(self):
        """Calculate current P&L"""
        if self.current_price is None:
            return 0.0
        
        if self.trade_type == TradeType.BUY:
            pnl = (self.current_price - self.entry_price) * self.lot_size * 100000
        else:  # SELL
            pnl = (self.entry_price - self.current_price) * self.lot_size * 100000
        
        return pnl - self.commission - (self.slippage * self.lot_size)
    
    def is_at_risk(self):
        """Check if position is at risk"""
        if self.current_price is None:
            return False
        
        if self.trade_type == TradeType.BUY:
            return self.current_price <= self.stop_loss
        else:
            return self.current_price >= self.stop_loss
    
    def is_at_target(self):
        """Check if position reached take profit"""
        if self.current_price is None:
            return False
        
        if self.trade_type == TradeType.BUY:
            return self.current_price >= self.take_profit
        else:
            return self.current_price <= self.take_profit
