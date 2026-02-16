"""
Safety Manager
Kill switches, circuit breakers, emergency stops, and safety protocols
"""
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, Dict, List
import logging

logger = logging.getLogger(__name__)


class SafetyStatus(str, Enum):
    """Safety system status"""
    NORMAL = "normal"
    WARNING = "warning"
    CIRCUIT_OPEN = "circuit_open"
    EMERGENCY_STOP = "emergency_stop"
    MANUAL_OVERRIDE = "manual_override"


class CircuitBreakerState(str, Enum):
    """Circuit breaker states"""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Stop trading
    HALF_OPEN = "half_open"  # Testing recovery


@dataclass
class SafetyAlert:
    """Safety alert"""
    alert_type: str
    severity: str  # INFO, WARNING, CRITICAL
    message: str
    account_id: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    details: Dict = field(default_factory=dict)


class CircuitBreaker:
    """Circuit breaker pattern for safety"""
    
    def __init__(
        self,
        account_id: str,
        max_consecutive_losses: int = 3,
        max_daily_loss_percent: float = 10.0,
        recovery_time_minutes: int = 30
    ):
        self.account_id = account_id
        self.state = CircuitBreakerState.CLOSED
        self.max_consecutive_losses = max_consecutive_losses
        self.max_daily_loss_percent = max_daily_loss_percent
        self.recovery_time_minutes = recovery_time_minutes
        
        self.consecutive_losses = 0
        self.daily_loss = 0.0
        self.daily_starting_balance = 0.0
        self.opened_at: Optional[datetime] = None
        self.last_trade_result: Optional[float] = None
        self.trade_count_today = 0
    
    def record_trade_result(self, pnl: float):
        """Record trade result and check breaker conditions"""
        self.last_trade_result = pnl
        self.trade_count_today += 1
        
        if pnl < 0:
            self.consecutive_losses += 1
            self.daily_loss += abs(pnl)
        else:
            self.consecutive_losses = 0  # Reset on winning trade
        
        # Check breach conditions
        if self.should_open():
            self.open()
    
    def should_open(self) -> bool:
        """Check if circuit should open"""
        # Breach 1: Too many consecutive losses
        if self.consecutive_losses >= self.max_consecutive_losses:
            logger.warning(f"🔴 Circuit breaker triggered: {self.consecutive_losses} consecutive losses")
            return True
        
        # Breach 2: Daily loss exceeds threshold
        if self.daily_starting_balance > 0:
            daily_loss_percent = (self.daily_loss / self.daily_starting_balance) * 100
            if daily_loss_percent >= self.max_daily_loss_percent:
                logger.warning(f"🔴 Circuit breaker triggered: Daily loss {daily_loss_percent:.2f}%")
                return True
        
        return False
    
    def open(self):
        """Open circuit (stop trading)"""
        self.state = CircuitBreakerState.OPEN
        self.opened_at = datetime.utcnow()
        logger.critical(f"🚨 CIRCUIT BREAKER OPENED for {self.account_id}")
    
    def close(self):
        """Close circuit (resume normal operation)"""
        self.state = CircuitBreakerState.CLOSED
        self.consecutive_losses = 0
        self.daily_loss = 0.0
        self.opened_at = None
        logger.info(f"[OK] Circuit breaker closed for {self.account_id}")
    
    def half_open(self):
        """Half-open (test recovery with small trades)"""
        self.state = CircuitBreakerState.HALF_OPEN
        logger.info(f"[WARN] Circuit breaker half-open (testing recovery) for {self.account_id}")
    
    def check_recovery(self) -> bool:
        """Check if enough time has passed to attempt recovery"""
        if self.state != CircuitBreakerState.OPEN or not self.opened_at:
            return False
        
        elapsed = datetime.utcnow() - self.opened_at
        recovery_timeout = timedelta(minutes=self.recovery_time_minutes)
        
        if elapsed >= recovery_timeout:
            self.half_open()
            return True
        
        return False
    
    def is_trading_allowed(self) -> bool:
        """Check if trading is allowed"""
        if self.state == CircuitBreakerState.OPEN:
            # Check if recovery time elapsed
            self.check_recovery()
        
        return self.state in [CircuitBreakerState.CLOSED, CircuitBreakerState.HALF_OPEN]


class KillSwitch:
    """Manual kill switch for emergency stops"""
    
    def __init__(self, account_id: str):
        self.account_id = account_id
        self.is_engaged = False
        self.engaged_at: Optional[datetime] = None
        self.reason: str = ""
        self.engaged_by: str = ""
    
    def engage(self, reason: str = "", engaged_by: str = "system"):
        """Engage kill switch"""
        self.is_engaged = True
        self.engaged_at = datetime.utcnow()
        self.reason = reason
        self.engaged_by = engaged_by
        logger.critical(f"[KILL] KILL SWITCH ENGAGED for {self.account_id}. Reason: {reason}")
    
    def disengage(self):
        """Disengage kill switch"""
        self.is_engaged = False
        self.engaged_at = None
        self.reason = ""
        logger.info(f"[OK] Kill switch disengaged for {self.account_id}")
    
    def get_status(self) -> Dict:
        """Get kill switch status"""
        return {
            "is_engaged": self.is_engaged,
            "engaged_at": self.engaged_at.isoformat() if self.engaged_at else None,
            "reason": self.reason,
            "engaged_by": self.engaged_by
        }


class SpreadMonitor:
    """Monitor spread spikes and pause trading if too high"""
    
    def __init__(self, account_id: str, max_spread_pips: float = 2.0, spike_threshold_pips: float = 5.0):
        self.account_id = account_id
        self.max_spread_pips = max_spread_pips
        self.spike_threshold_pips = spike_threshold_pips
        self.current_spread: Optional[float] = None
        self.avg_spread: Optional[float] = None
        self.spread_history: List[float] = []
        self.max_history = 100
        self.is_spread_ok = True
    
    def update_spread(self, bid: float, ask: float, symbol: str = ""):
        """Update current spread"""
        spread_pips = (ask - bid) * 10000
        self.spread_history.append(spread_pips)
        
        # Keep only recent spreads
        if len(self.spread_history) > self.max_history:
            self.spread_history.pop(0)
        
        self.current_spread = spread_pips
        self.avg_spread = sum(self.spread_history) / len(self.spread_history)
        
        # Check for spike
        if self.avg_spread and spread_pips > self.avg_spread + self.spike_threshold_pips:
            logger.warning(f"[WARN] Spread spike detected for {symbol}: {spread_pips:.2f} pips (avg: {self.avg_spread:.2f})")
            self.is_spread_ok = False
        elif spread_pips > self.max_spread_pips:
            logger.warning(f"[WARN] Spread too high for {symbol}: {spread_pips:.2f} pips (max: {self.max_spread_pips})")
            self.is_spread_ok = False
        else:
            self.is_spread_ok = True
    
    def should_pause_trading(self) -> bool:
        """Check if should pause due to spread"""
        return not self.is_spread_ok
    
    def get_status(self) -> Dict:
        """Get spread status"""
        return {
            "current_spread_pips": self.current_spread,
            "average_spread_pips": self.avg_spread,
            "max_allowed_pips": self.max_spread_pips,
            "spike_threshold_pips": self.spike_threshold_pips,
            "is_spread_ok": self.is_spread_ok
        }


class RiskThresholdGuard:
    """Guard against excessive risk"""
    
    def __init__(
        self,
        account_id: str,
        max_daily_trades: int = 20,
        min_interval_seconds: int = 5
    ):
        self.account_id = account_id
        self.max_daily_trades = max_daily_trades
        self.min_interval_seconds = min_interval_seconds
        self.trade_timestamps: List[datetime] = []
        self.last_trade_time: Optional[datetime] = None
    
    def can_place_trade(self) -> tuple[bool, str]:
        """Check if trade can be placed"""
        now = datetime.utcnow()
        
        # Check daily trade limit
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_trades = len([t for t in self.trade_timestamps if t >= today_start])
        
        if today_trades >= self.max_daily_trades:
            return False, f"Daily trade limit reached ({self.max_daily_trades})"
        
        # Check minimum interval between trades
        if self.last_trade_time:
            elapsed = (now - self.last_trade_time).total_seconds()
            if elapsed < self.min_interval_seconds:
                return False, f"Too many trades too quickly (min {self.min_interval_seconds}s)"
        
        return True, ""
    
    def record_trade(self):
        """Record trade placement"""
        now = datetime.utcnow()
        self.trade_timestamps.append(now)
        self.last_trade_time = now
        
        # Clean old timestamps
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        self.trade_timestamps = [t for t in self.trade_timestamps if t >= today_start]


class SafetyManager:
    """Central safety management system"""
    
    def __init__(self, account_id: str):
        self.account_id = account_id
        self.status = SafetyStatus.NORMAL
        self.kill_switch = KillSwitch(account_id)
        self.circuit_breaker = CircuitBreaker(account_id)
        self.spread_monitor = SpreadMonitor(account_id)
        self.risk_guard = RiskThresholdGuard(account_id)
        self.alerts: List[SafetyAlert] = []
        self.max_alerts = 1000
        
        logger.info(f"[SAFE] Safety Manager initialized for {account_id}")
    
    def can_trade(self) -> tuple[bool, str]:
        """Master check: can we trade?"""
        
        # Kill switch override
        if self.kill_switch.is_engaged:
            return False, f"[KILL] KILL SWITCH ENGAGED: {self.kill_switch.reason}"
        
        # Circuit breaker check
        if not self.circuit_breaker.is_trading_allowed():
            if self.circuit_breaker.state == CircuitBreakerState.HALF_OPEN:
                return True, "[WARN] WARNING: Circuit breaker in half-open state"
            return False, "[CIRCUIT] Circuit breaker open - trading paused"
        
        # Spread check
        if self.spread_monitor.should_pause_trading():
            return False, f"[WARN] Spread too high: {self.spread_monitor.current_spread:.2f} pips"
        
        # Risk guard check
        can_trade, reason = self.risk_guard.can_place_trade()
        if not can_trade:
            return False, f"[WARN] Risk guard: {reason}"
        
        return True, ""
    
    def on_trade_closed(self, pnl: float, trade_info: Dict = None):
        """Called when a trade closes"""
        # Update circuit breaker
        self.circuit_breaker.record_trade_result(pnl)
        
        # Check if circuit opened
        if self.circuit_breaker.state == CircuitBreakerState.OPEN:
            self.add_alert(
                "circuit_breaker_open",
                "CRITICAL",
                f"Circuit breaker opened after trade: ${pnl:.2f}",
                trade_info or {}
            )
            self.status = SafetyStatus.CIRCUIT_OPEN
        
        # Log trade result
        status_icon = "[OK]" if pnl > 0 else "[LOSS]"
        logger.info(f"{status_icon} Trade closed: ${pnl:.2f} | Consecutive losses: {self.circuit_breaker.consecutive_losses}")
    
    def on_market_update(self, market_data: Dict):
        """Called on market data update"""
        # Update spread monitor
        if "bid" in market_data and "ask" in market_data:
            self.spread_monitor.update_spread(
                market_data["bid"],
                market_data["ask"],
                market_data.get("symbol", "")
            )
            
            if self.spread_monitor.should_pause_trading():
                self.add_alert(
                    "spread_spike",
                    "WARNING",
                    f"Spread spike detected",
                    market_data
                )
    
    def add_alert(self, alert_type: str, severity: str, message: str, details: Dict = None):
        """Add safety alert"""
        alert = SafetyAlert(
            alert_type=alert_type,
            severity=severity,
            message=message,
            account_id=self.account_id,
            details=details or {}
        )
        
        self.alerts.append(alert)
        
        # Keep only recent alerts
        if len(self.alerts) > self.max_alerts:
            self.alerts.pop(0)
        
        # Log based on severity
        if severity == "CRITICAL":
            logger.critical(f"🚨 {message}")
        elif severity == "WARNING":
            logger.warning(f"⚠️ {message}")
        else:
            logger.info(f"ℹ️ {message}")
    
    def engage_kill_switch(self, reason: str, engaged_by: str = "system"):
        """Emergency: engage kill switch"""
        self.kill_switch.engage(reason, engaged_by)
        self.status = SafetyStatus.MANUAL_OVERRIDE
        self.add_alert("kill_switch", "CRITICAL", f"Kill switch engaged: {reason}")
    
    def disengage_kill_switch(self):
        """Disengage kill switch"""
        self.kill_switch.disengage()
        self.status = SafetyStatus.NORMAL
        self.add_alert("kill_switch", "INFO", "Kill switch disengaged")
    
    def reset_circuit_breaker(self):
        """Manually reset circuit breaker"""
        self.circuit_breaker.close()
        self.status = SafetyStatus.NORMAL
        self.add_alert("circuit_reset", "INFO", "Circuit breaker manually reset")
    
    def record_trade_placement(self):
        """Record that a trade was placed"""
        self.risk_guard.record_trade()
    
    def get_safety_status(self) -> Dict:
        """Get complete safety status"""
        return {
            "overall_status": self.status.value,
            "kill_switch": self.kill_switch.get_status(),
            "circuit_breaker": {
                "state": self.circuit_breaker.state.value,
                "consecutive_losses": self.circuit_breaker.consecutive_losses,
                "daily_loss": round(self.circuit_breaker.daily_loss, 2),
                "opened_at": self.circuit_breaker.opened_at.isoformat() if self.circuit_breaker.opened_at else None,
                "trading_allowed": self.circuit_breaker.is_trading_allowed()
            },
            "spread_monitor": self.spread_monitor.get_status(),
            "recent_alerts": [
                {
                    "type": a.alert_type,
                    "severity": a.severity,
                    "message": a.message,
                    "timestamp": a.timestamp.isoformat()
                }
                for a in self.alerts[-10:]  # Last 10 alerts
            ]
        }
    
    def get_recent_alerts(self, limit: int = 50) -> List[Dict]:
        """Get recent alerts"""
        return [
            {
                "type": a.alert_type,
                "severity": a.severity,
                "message": a.message,
                "timestamp": a.timestamp.isoformat(),
                "details": a.details
            }
            for a in self.alerts[-limit:]
        ]


# Global safety managers per account
_safety_managers: Dict[str, SafetyManager] = {}


def get_safety_manager(account_id: str) -> SafetyManager:
    """Get or create safety manager for account"""
    if account_id not in _safety_managers:
        _safety_managers[account_id] = SafetyManager(account_id)
    return _safety_managers[account_id]
