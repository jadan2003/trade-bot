"""
Portfolio Manager
Manages account balance, equity, P&L, and performance metrics
"""
from typing import Optional, Dict
from datetime import datetime


class PortfolioManager:
    """Manages portfolio metrics and performance"""
    
    def __init__(self, account_id: str, initial_balance: float):
        self.account_id = account_id
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.equity = initial_balance
        
        self.opening_balance = initial_balance
        self.daily_opening_balance = initial_balance
        
        # PnL Tracking
        self.daily_pnl = 0.0
        self.monthly_pnl = 0.0
        self.total_pnl = 0.0
        
        # Trade Statistics
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.consecutive_wins = 0
        self.consecutive_losses = 0
        self.max_consecutive_losses = 0
        
        # Drawdown Tracking
        self.peak_equity = initial_balance
        self.max_drawdown = 0.0
        self.current_drawdown = 0.0
        
        # Performance Metrics
        self.profit_factor = 0.0
        self.expectancy = 0.0
        self.recovery_factor = 0.0
        self.sharpe_ratio = 0.0
        
        # Position Tracking
        self.open_positions = 0
        self.margin_used = 0.0
        self.margin_level = 100.0
        
        self.last_update = datetime.utcnow()
    
    def update_equity(self, current_equity: float, open_positions_pnl: float):
        """Update account equity"""
        self.equity = self.balance + open_positions_pnl
        
        # Update drawdown
        if self.equity > self.peak_equity:
            self.peak_equity = self.equity
        
        self.current_drawdown = ((self.peak_equity - self.equity) / self.peak_equity) * 100 if self.peak_equity > 0 else 0
        
        if self.current_drawdown > self.max_drawdown:
            self.max_drawdown = self.current_drawdown
        
        self.last_update = datetime.utcnow()
    
    def record_trade_result(self, pnl: float, commission: float = 0.0, is_winning: bool = None):
        """Record completed trade"""
        net_pnl = pnl - commission
        
        # Determine if winning or losing
        if is_winning is None:
            is_winning = net_pnl >= 0
        
        # Update balance
        self.balance += net_pnl
        
        # Update PnL
        self.daily_pnl += net_pnl
        self.monthly_pnl += net_pnl
        self.total_pnl += net_pnl
        
        # Update trade stats
        self.total_trades += 1
        
        if is_winning:
            self.winning_trades += 1
            self.consecutive_wins += 1
            self.consecutive_losses = 0
        else:
            self.losing_trades += 1
            self.consecutive_losses += 1
            self.consecutive_wins = 0
        
        if self.consecutive_losses > self.max_consecutive_losses:
            self.max_consecutive_losses = self.consecutive_losses
    
    def get_win_rate(self) -> float:
        """Calculate win rate"""
        if self.total_trades == 0:
            return 0.0
        return (self.winning_trades / self.total_trades) * 100
    
    def get_profit_factor(self, gross_profit: float, gross_loss: float) -> float:
        """Calculate profit factor"""
        if gross_loss <= 0:
            return 0.0
        return gross_profit / abs(gross_loss)
    
    def set_profit_factor(self, factor: float):
        """Set profit factor"""
        self.profit_factor = factor
    
    def get_expectancy(self) -> float:
        """Calculate expected profit per trade"""
        if self.total_trades == 0:
            return 0.0
        return self.total_pnl / self.total_trades
    
    def calculate_metrics(self):
        """Calculate all performance metrics"""
        self.expectancy = self.get_expectancy()
    
    def get_performance_summary(self) -> dict:
        """Get complete performance summary"""
        return {
            "account_id": self.account_id,
            "balance": self.balance,
            "equity": self.equity,
            "daily_pnl": self.daily_pnl,
            "daily_pnl_percent": (self.daily_pnl / self.daily_opening_balance * 100) if self.daily_opening_balance > 0 else 0,
            "monthly_pnl": self.monthly_pnl,
            "total_pnl": self.total_pnl,
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
            "win_rate": self.get_win_rate(),
            "consecutive_wins": self.consecutive_wins,
            "consecutive_losses": self.consecutive_losses,
            "max_consecutive_losses": self.max_consecutive_losses,
            "profit_factor": self.profit_factor,
            "expectancy": self.expectancy,
            "recovery_factor": self.recovery_factor,
            "sharpe_ratio": self.sharpe_ratio,
            "current_drawdown": self.current_drawdown,
            "max_drawdown": self.max_drawdown,
            "peak_equity": self.peak_equity,
            "open_positions": self.open_positions,
            "margin_used": self.margin_used,
            "margin_level": self.margin_level,
            "last_update": self.last_update.isoformat()
        }
    
    def reset_daily_stats(self):
        """Reset daily statistics"""
        self.daily_pnl = 0.0
        self.daily_opening_balance = self.balance
    
    def set_open_positions(self, count: int):
        """Set number of open positions"""
        self.open_positions = count
    
    def set_margin_info(self, used: float, level: float):
        """Set margin information"""
        self.margin_used = used
        self.margin_level = level
