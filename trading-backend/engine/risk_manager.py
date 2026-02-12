"""
Risk Management Engine
Enforces all risk controls and safeguards
"""
from dataclasses import dataclass
from datetime import datetime, time
from typing import Optional, Tuple
from enum import Enum


class RiskViolation(Enum):
    """Risk violation types"""
    DAILY_LOSS_EXCEEDED = "daily_loss_exceeded"
    MAX_DRAWDOWN_EXCEEDED = "max_drawdown_exceeded"
    MAX_TRADES_EXCEEDED = "max_trades_exceeded"
    MAX_SPREAD_EXCEEDED = "max_spread_exceeded"
    CONSECUTIVE_LOSSES = "consecutive_losses"
    HIGH_VOLATILITY = "high_volatility"
    OUTSIDE_SESSION = "outside_session"
    POSITION_SIZE_TOO_LARGE = "position_size_too_large"
    INSUFFICIENT_RR = "insufficient_rr"
    RECOVERY_MODE_ACTIVE = "recovery_mode_active"


@dataclass
class RiskCheckResult:
    """Result of a risk check"""
    allowed: bool
    violation: Optional[RiskViolation] = None
    message: str = ""
    recommended_action: Optional[str] = None


class RiskManager:
    """Manages all risk controls and validations"""
    
    def __init__(self, config):
        self.config = config
        self.daily_loss = 0.0
        self.trades_today = 0
        self.consecutive_losses = 0
        self.consecutive_wins = 0
        
    def check_daily_loss(self, pnl: float, account_balance: float) -> RiskCheckResult:
        """Check if daily loss limit exceeded"""
        current_daily_loss = self.daily_loss + pnl
        
        # Check USD-based limit
        if self.config.max_daily_loss_usd and current_daily_loss > self.config.max_daily_loss_usd:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.DAILY_LOSS_EXCEEDED,
                message=f"Daily loss limit ${self.config.max_daily_loss_usd} exceeded",
                recommended_action="Stop trading until next session"
            )
        
        # Check percentage-based limit
        loss_percent = (current_daily_loss / account_balance) * 100
        if loss_percent > self.config.max_daily_loss_percent:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.DAILY_LOSS_EXCEEDED,
                message=f"Daily loss {loss_percent:.2f}% exceeds limit {self.config.max_daily_loss_percent}%",
                recommended_action="Stop trading until next session"
            )
        
        return RiskCheckResult(allowed=True)
    
    def check_drawdown(self, current_equity: float, peak_equity: float) -> RiskCheckResult:
        """Check if max drawdown limit exceeded"""
        if peak_equity == 0:
            return RiskCheckResult(allowed=True)
        
        drawdown_percent = ((peak_equity - current_equity) / peak_equity) * 100
        
        if drawdown_percent > self.config.max_drawdown_percent:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.MAX_DRAWDOWN_EXCEEDED,
                message=f"Drawdown {drawdown_percent:.2f}% exceeds limit {self.config.max_drawdown_percent}%",
                recommended_action="Halt trading - enter recovery mode"
            )
        
        return RiskCheckResult(allowed=True)
    
    def check_trade_limits(self, open_positions: int, daily_trades: int) -> RiskCheckResult:
        """Check max open trades and daily trade limits"""
        if open_positions >= self.config.max_open_trades:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.MAX_TRADES_EXCEEDED,
                message=f"Max open positions {self.config.max_open_trades} reached",
                recommended_action="Close a position before opening new ones"
            )
        
        if daily_trades >= self.config.max_daily_trades:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.MAX_TRADES_EXCEEDED,
                message=f"Daily trade limit {self.config.max_daily_trades} reached",
                recommended_action="Wait until next session"
            )
        
        return RiskCheckResult(allowed=True)
    
    def check_spread(self, spread_pip: float) -> RiskCheckResult:
        """Check if spread is acceptable"""
        if spread_pip > self.config.max_spread_pip:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.MAX_SPREAD_EXCEEDED,
                message=f"Spread {spread_pip} pips exceeds limit {self.config.max_spread_pip}",
                recommended_action="Wait for better spread conditions"
            )
        
        return RiskCheckResult(allowed=True)
    
    def check_rr_ratio(self, rr: float) -> RiskCheckResult:
        """Check if Risk/Reward ratio meets minimum"""
        if rr < self.config.min_rr_ratio:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.INSUFFICIENT_RR,
                message=f"RR {rr:.2f} below minimum {self.config.min_rr_ratio}",
                recommended_action="Adjust take profit or move SL closer"
            )
        
        return RiskCheckResult(allowed=True)
    
    def check_position_size(self, position_value: float, account_balance: float) -> RiskCheckResult:
        """Check if position size exceeds max"""
        position_percent = (position_value / account_balance) * 100
        
        if position_percent > self.config.max_position_size:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.POSITION_SIZE_TOO_LARGE,
                message=f"Position {position_percent:.2f}% exceeds max {self.config.max_position_size}%",
                recommended_action="Reduce lot size"
            )
        
        return RiskCheckResult(allowed=True)
    
    def check_consecutive_losses(self) -> RiskCheckResult:
        """Check consecutive loss limit"""
        if self.consecutive_losses >= self.config.consecutive_loss_limit:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.CONSECUTIVE_LOSSES,
                message=f"Consecutive losses {self.consecutive_losses} reached limit",
                recommended_action="Stop trading - reassess strategy"
            )
        
        return RiskCheckResult(allowed=True)
    
    def check_session_restriction(self, current_time: datetime) -> RiskCheckResult:
        """Check if current time is allowed for trading"""
        hour = current_time.hour
        
        # London session: 8-17 GMT
        if self.config.disable_london_open and 8 <= hour < 17:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.OUTSIDE_SESSION,
                message="London session trading disabled",
                recommended_action="Wait for another session"
            )
        
        # NY session: 13-22 GMT
        if self.config.disable_ny_open and 13 <= hour < 22:
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.OUTSIDE_SESSION,
                message="NY session trading disabled",
                recommended_action="Wait for another session"
            )
        
        # Asian session: 23-8 GMT
        if self.config.disable_asian and (hour >= 23 or hour < 8):
            return RiskCheckResult(
                allowed=False,
                violation=RiskViolation.OUTSIDE_SESSION,
                message="Asian session trading disabled",
                recommended_action="Wait for London open"
            )
        
        return RiskCheckResult(allowed=True)
    
    def check_volatility(self, atr: float) -> RiskCheckResult:
        """Check if volatility is too high"""
        if self.config.skip_high_volatility and self.config.max_volatility_atr:
            if atr > self.config.max_volatility_atr:
                return RiskCheckResult(
                    allowed=False,
                    violation=RiskViolation.HIGH_VOLATILITY,
                    message=f"ATR {atr} exceeds max {self.config.max_volatility_atr}",
                    recommended_action="Wait for volatility to decrease"
                )
        
        return RiskCheckResult(allowed=True)
    
    def execute_full_risk_check(self, **kwargs) -> Tuple[bool, list]:
        """
        Execute full risk check suite
        Returns: (allowed, violations_list)
        """
        violations = []
        
        checks = [
            ("spread", lambda: self.check_spread(kwargs.get("spread_pip", 0))),
            ("rr_ratio", lambda: self.check_rr_ratio(kwargs.get("rr", 2.0))),
            ("position_size", lambda: self.check_position_size(
                kwargs.get("position_value", 0),
                kwargs.get("account_balance", 10000)
            )),
            ("daily_loss", lambda: self.check_daily_loss(
                kwargs.get("pnl", 0),
                kwargs.get("account_balance", 10000)
            )),
            ("trade_limits", lambda: self.check_trade_limits(
                kwargs.get("open_positions", 0),
                kwargs.get("daily_trades", 0)
            )),
            ("session", lambda: self.check_session_restriction(
                kwargs.get("current_time", datetime.utcnow())
            )),
            ("volatility", lambda: self.check_volatility(kwargs.get("atr", 0))),
        ]
        
        for check_name, check_func in checks:
            result = check_func()
            if not result.allowed:
                violations.append({
                    "check": check_name,
                    "violation": result.violation.value,
                    "message": result.message,
                    "recommended_action": result.recommended_action
                })
        
        return len(violations) == 0, violations
    
    def record_trade_result(self, pnl: float, is_winning: bool):
        """Update consecutive win/loss tracking"""
        if is_winning:
            self.consecutive_wins += 1
            self.consecutive_losses = 0
        else:
            self.consecutive_losses += 1
            self.consecutive_wins = 0
            self.daily_loss += abs(pnl)
        
        self.trades_today += 1
    
    def get_adaptive_risk(self) -> float:
        """Get risk per trade with adaptive reduction"""
        if not self.config.adaptive_risk_reduction:
            return self.config.risk_per_trade
        
        if self.consecutive_losses >= self.config.risk_reduction_after_losses:
            reduction = self.config.risk_reduction_percent / 100
            return self.config.risk_per_trade * (1 - reduction)
        
        return self.config.risk_per_trade
    
    def reset_daily_stats(self):
        """Reset daily statistics at session end"""
        self.daily_loss = 0.0
        self.trades_today = 0
        self.consecutive_wins = 0
        self.consecutive_losses = 0
