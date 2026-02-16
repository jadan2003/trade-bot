"""
Safety Management API Routes
Kill switch, circuit breaker, health, and safety controls
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from datetime import datetime
from typing import Dict, List, Optional
from engine.safety_manager import get_safety_manager, SafetyStatus
from engine.health_monitor import get_health_monitor, HealthStatus
from config.logging import LoggerSetup, get_audit_logger

router = APIRouter(tags=["Safety"])
logger = LoggerSetup.get_logger(__name__)
audit_logger = get_audit_logger()


# ============================================================================
# Request/Response Models
# ============================================================================

class SafetyStatusResponse(BaseModel):
    """Safety status response"""
    account_id: str
    overall_status: str
    kill_switch: Dict
    circuit_breaker: Dict
    spread_monitor: Dict
    risk_guard: Dict
    alerts: List[Dict]
    timestamp: str


class KillSwitchRequest(BaseModel):
    """Kill switch control request"""
    reason: str
    engaged_by: str = "API"


class CircuitBreakerResetRequest(BaseModel):
    """Circuit breaker reset request"""
    reason: str = "Manual reset"


class HealthReportResponse(BaseModel):
    """Health report response"""
    overall_status: str
    system: Dict
    heartbeat: Dict
    broker: Dict
    database: Dict
    services: Dict
    timestamp: str


class AlertResponse(BaseModel):
    """Single alert response"""
    id: int
    timestamp: str
    level: str
    message: str
    component: str


# ============================================================================
# Safety Status Endpoints
# ============================================================================

@router.get("/status/{account_id}", response_model=SafetyStatusResponse)
async def get_safety_status(account_id: str):
    """
    Get complete safety status for account
    
    Returns:
    - Kill switch status (engaged/disengaged)
    - Circuit breaker state (CLOSED/OPEN/HALF_OPEN)
    - Spread monitor data
    - Risk guard status
    - Recent safety alerts
    """
    try:
        safety_manager = get_safety_manager(account_id)
        status = safety_manager.get_safety_status()
        
        logger.info(f"📊 Safety status retrieved for {account_id}: {status['overall_status']}")
        
        return SafetyStatusResponse(
            account_id=account_id,
            overall_status=status['overall_status'],
            kill_switch=status['kill_switch'],
            circuit_breaker=status['circuit_breaker'],
            spread_monitor=status['spread_monitor'],
            risk_guard=status['risk_guard'],
            alerts=status['recent_alerts'],
            timestamp=datetime.utcnow().isoformat()
        )
    except Exception as e:
        logger.error(f"[ERR] Error getting safety status for {account_id}: {str(e)}", exc_info=True)
        raise HTTPException(500, f"Error retrieving safety status: {str(e)}")


# ============================================================================
# Kill Switch Endpoints
# ============================================================================

@router.post("/kill-switch/engage")
async def engage_kill_switch(account_id: str, request: KillSwitchRequest):
    """
    Engage emergency kill switch
    
    Immediately stops all trading for the account
    """
    try:
        safety_manager = get_safety_manager(account_id)
        safety_manager.engage_kill_switch(request.reason, request.engaged_by)
        
        audit_logger.log_kill_switch_engaged(account_id, request.reason, request.engaged_by)
        logger.critical(f"[KILL] Kill switch ENGAGED for {account_id} by {request.engaged_by}: {request.reason}")
        
        return {
            "status": "success",
            "message": "Kill switch engaged",
            "account_id": account_id,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"[ERR] Error engaging kill switch: {str(e)}", exc_info=True)
        raise HTTPException(500, f"Error engaging kill switch: {str(e)}")


@router.post("/kill-switch/disengage")
async def disengage_kill_switch(account_id: str):
    """
    Disengage kill switch
    
    Resume trading operations
    """
    try:
        safety_manager = get_safety_manager(account_id)
        
        if not safety_manager.kill_switch.is_engaged:
            return {
                "status": "warning",
                "message": "Kill switch not engaged",
                "account_id": account_id,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        safety_manager.disengage_kill_switch()
        
        logger.info(f"[OK] Kill switch DISENGAGED for {account_id}")
        
        return {
            "status": "success",
            "message": "Kill switch disengaged",
            "account_id": account_id,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"[ERR] Error disengaging kill switch: {str(e)}", exc_info=True)
        raise HTTPException(500, f"Error disengaging kill switch: {str(e)}")


@router.get("/kill-switch/status/{account_id}")
async def get_kill_switch_status(account_id: str):
    """Get kill switch status"""
    try:
        safety_manager = get_safety_manager(account_id)
        status = safety_manager.kill_switch
        
        return {
            "is_engaged": status.is_engaged,
            "engaged_at": status.engaged_at.isoformat() if status.engaged_at else None,
            "reason": status.reason,
            "engaged_by": status.engaged_by
        }
    except Exception as e:
        logger.error(f"[ERR] Error getting kill switch status: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Circuit Breaker Endpoints
# ============================================================================

@router.get("/circuit-breaker/status/{account_id}")
async def get_circuit_breaker_status(account_id: str):
    """Get circuit breaker status"""
    try:
        safety_manager = get_safety_manager(account_id)
        cb = safety_manager.circuit_breaker
        
        return {
            "state": cb.state.value,
            "consecutive_losses": cb.consecutive_losses,
            "daily_loss_percent": round(cb.daily_loss_percent, 2),
            "opened_at": cb.opened_at.isoformat() if cb.opened_at else None,
            "recovery_possible_at": (
                (cb.opened_at + cb.recovery_time).isoformat() 
                if cb.opened_at else None
            ),
            "loss_history": cb.loss_history[-10:],  # Last 10 trades
            "is_recovery_ready": cb.is_recovery_ready() if cb.opened_at else False
        }
    except Exception as e:
        logger.error(f"[ERR] Error getting circuit breaker status: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.post("/circuit-breaker/reset")
async def reset_circuit_breaker(account_id: str, request: CircuitBreakerResetRequest):
    """
    Manually reset circuit breaker
    
    Resets the breaker to CLOSED state
    Use only after fixing the underlying issues
    """
    try:
        safety_manager = get_safety_manager(account_id)
        cb = safety_manager.circuit_breaker
        
        if cb.state.value == "CLOSED":
            return {
                "status": "warning",
                "message": "Circuit breaker already closed",
                "account_id": account_id
            }
        
        cb.reset()
        logger.info(f"♻️ Circuit breaker RESET for {account_id}: {request.reason}")
        
        return {
            "status": "success",
            "message": "Circuit breaker reset",
            "account_id": account_id,
            "new_state": cb.state.value,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"[ERR] Error resetting circuit breaker: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.post("/circuit-breaker/test-recovery")
async def test_circuit_breaker_recovery(account_id: str):
    """
    Test if circuit breaker is ready for recovery (HALF_OPEN state)
    
    After 30 min recovery time, this transitions the breaker to HALF_OPEN
    """
    try:
        safety_manager = get_safety_manager(account_id)
        cb = safety_manager.circuit_breaker
        
        if cb.check_recovery():
            logger.info(f"⚡ Circuit breaker ready for recovery testing ({account_id})")
            return {
                "status": "success",
                "message": "Circuit breaker moved to HALF_OPEN for testing",
                "new_state": cb.state.value,
                "account_id": account_id
            }
        else:
            seconds_until_recovery = 0
            if cb.opened_at:
                elapsed = (datetime.utcnow() - cb.opened_at).total_seconds()
                seconds_until_recovery = max(0, int(cb.recovery_time.total_seconds() - elapsed))
            
            return {
                "status": "warning",
                "message": f"Circuit breaker not ready for recovery",
                "current_state": cb.state.value,
                "seconds_until_recovery": seconds_until_recovery,
                "account_id": account_id
            }
    except Exception as e:
        logger.error(f"❌ Error testing circuit breaker recovery: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Spread Monitor Endpoints
# ============================================================================

@router.get("/spread-monitor/status/{account_id}")
async def get_spread_monitor_status(account_id: str):
    """Get spread monitor status"""
    try:
        safety_manager = get_safety_manager(account_id)
        sm = safety_manager.spread_monitor
        
        return {
            "is_spread_ok": sm.is_spread_ok,
            "current_spread_pips": round(sm.current_spread, 3),
            "max_allowed_pips": sm.max_spread_pips,
            "avg_spread_pips": round(sm.avg_spread, 3),
            "spike_threshold_pips": sm.spike_threshold_pips,
            "spike_detected": sm.spike_detected,
            "last_update": sm.last_update.isoformat() if sm.last_update else None
        }
    except Exception as e:
        logger.error(f"[ERR] Error getting spread monitor status: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Risk Guard Endpoints
# ============================================================================

@router.get("/risk-guard/status/{account_id}")
async def get_risk_guard_status(account_id: str):
    """Get risk guard status"""
    try:
        safety_manager = get_safety_manager(account_id)
        rg = safety_manager.risk_guard
        
        # Today's trades
        today_trades = len([t for t in rg.trade_timestamps])
        
        # Time until next trade allowed
        seconds_until_next_trade = 0
        if rg.last_trade_time:
            elapsed = (datetime.utcnow() - rg.last_trade_time).total_seconds()
            seconds_until_next_trade = max(0, int(rg.min_interval_seconds - elapsed))
        
        return {
            "can_place_trade": rg.can_place_trade()[0],
            "max_daily_trades": rg.max_daily_trades,
            "today_trades": today_trades,
            "trades_remaining": max(0, rg.max_daily_trades - today_trades),
            "min_interval_seconds": rg.min_interval_seconds,
            "last_trade_time": rg.last_trade_time.isoformat() if rg.last_trade_time else None,
            "seconds_until_next_trade": seconds_until_next_trade
        }
    except Exception as e:
        logger.error(f"❌ Error getting risk guard status: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Alerts Endpoints
# ============================================================================

@router.get("/alerts/{account_id}", response_model=List[AlertResponse])
async def get_safety_alerts(account_id: str, limit: int = Query(50, ge=1, le=1000)):
    """
    Get recent safety alerts for account
    
    Parameters:
    - limit: Number of alerts to return (1-1000)
    """
    try:
        safety_manager = get_safety_manager(account_id)
        alerts = safety_manager.get_recent_alerts(limit=limit)
        
        return [
            AlertResponse(
                id=i,
                timestamp=alert['timestamp'],
                level=alert['level'],
                message=alert['message'],
                component=alert['component']
            )
            for i, alert in enumerate(alerts)
        ]
    except Exception as e:
        logger.error(f"❌ Error getting safety alerts: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.delete("/alerts/{account_id}")
async def clear_safety_alerts(account_id: str):
    """Clear all alerts for account"""
    try:
        safety_manager = get_safety_manager(account_id)
        initial_count = len(safety_manager.alerts)
        safety_manager.alerts.clear()
        
        logger.info(f"🗑️ Cleared {initial_count} alerts for {account_id}")
        
        return {
            "status": "success",
            "message": f"Cleared {initial_count} alerts",
            "account_id": account_id
        }
    except Exception as e:
        logger.error(f"❌ Error clearing alerts: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Health Endpoints
# ============================================================================

@router.get("/health", response_model=HealthReportResponse)
async def get_health_report():
    """
    Get complete system health report
    
    Returns:
    - Overall system status
    - System resources (CPU, Memory, Disk)
    - Server heartbeat status
    - Broker connection status
    - Database connection status
    """
    try:
        health_monitor = get_health_monitor()
        report = health_monitor.get_health_report()
        
        return HealthReportResponse(
            overall_status=report['overall_status'],
            system=report['system'],
            heartbeat=report['heartbeat'],
            broker=report['broker'],
            database=report['database'],
            services=report['services'],
            timestamp=report['timestamp']
        )
    except Exception as e:
        logger.error(f"❌ Error getting health report: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/health/history")
async def get_health_history(limit: int = Query(100, ge=1, le=1000)):
    """
    Get health metrics history
    
    Parameters:
    - limit: Number of historical data points (1-1000)
    """
    try:
        health_monitor = get_health_monitor()
        history = health_monitor.get_metrics_history(limit=limit)
        
        return {
            "count": len(history),
            "history": history,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"❌ Error getting health history: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.post("/health/heartbeat")
async def trigger_heartbeat():
    """
    Manually trigger a heartbeat
    
    Used for health checks and monitoring
    """
    try:
        health_monitor = get_health_monitor()
        health_monitor.beat()
        
        return {
            "status": "success",
            "message": "Heartbeat recorded",
            "timestamp": datetime.utcnow().isoformat(),
            "heartbeat_count": health_monitor.heartbeat.heartbeat_count,
            "uptime_seconds": int(health_monitor.heartbeat.get_uptime().total_seconds())
        }
    except Exception as e:
        logger.error(f"❌ Error triggering heartbeat: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Safety Check Endpoint
# ============================================================================

@router.get("/check/{account_id}")
async def check_safety_before_trade(account_id: str, symbol: str = Query(...)):
    """
    Pre-trade safety check
    
    Call before placing any trade to ensure it's safe
    """
    try:
        safety_manager = get_safety_manager(account_id)
        can_trade, reason = safety_manager.can_trade()
        
        if can_trade:
            logger.debug(f"✅ Safety check passed for {account_id} on {symbol}")
        else:
            logger.warning(f"⚠️ Safety check failed for {account_id} on {symbol}: {reason}")
        
        return {
            "account_id": account_id,
            "symbol": symbol,
            "can_trade": can_trade,
            "reason": reason,
            "safety_status": safety_manager.get_safety_status()['overall_status'],
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"❌ Error checking safety: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))
