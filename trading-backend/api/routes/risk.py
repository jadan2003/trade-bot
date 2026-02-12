"""Risk management routes"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

router = APIRouter()


class RiskConfigUpdate(BaseModel):
    risk_per_trade: Optional[float] = None
    max_daily_loss_percent: Optional[float] = None
    max_drawdown_percent: Optional[float] = None
    max_open_trades: Optional[int] = None
    max_spread_pip: Optional[float] = None
    min_rr_ratio: Optional[float] = None
    consecutive_loss_limit: Optional[int] = None


@router.get("/config/{account_id}")
async def get_risk_config(account_id: str):
    """Get risk configuration for account"""
    return {
        "account_id": account_id,
        "risk_per_trade": 1.0,
        "max_daily_loss_percent": 5.0,
        "max_drawdown_percent": 10.0,
        "max_open_trades": 3,
        "max_spread_pip": 2.0,
        "min_rr_ratio": 1.5,
        "consecutive_loss_limit": 3,
        "max_position_size": 2.0,
        "allowed_sessions": "London,NY",
        "disable_london_open": False,
        "skip_high_volatility": True,
        "trailing_stop_activation_percent": 75.0,
        "breakeven_activation_percent": 50.0,
        "adaptive_risk_reduction": True
    }


@router.put("/config/{account_id}")
async def update_risk_config(account_id: str, config: RiskConfigUpdate):
    """Update risk configuration"""
    return {
        "status": "success",
        "account_id": account_id,
        "updated_at": datetime.utcnow().isoformat(),
        "message": "Risk configuration updated successfully"
    }


@router.get("/violations")
async def check_risk_violations(account_id: str):
    """Check for any active risk violations"""
    return {
        "account_id": account_id,
        "violations": [],
        "is_trading_allowed": True,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.post("/pause-trading")
async def pause_trading(account_id: str, reason: str):
    """Pause trading for an account"""
    return {
        "status": "success",
        "account_id": account_id,
        "trading_paused": True,
        "reason": reason,
        "paused_at": datetime.utcnow().isoformat()
    }


@router.post("/resume-trading")
async def resume_trading(account_id: str):
    """Resume trading for an account"""
    return {
        "status": "success",
        "account_id": account_id,
        "trading_resumed": True,
        "resumed_at": datetime.utcnow().isoformat()
    }


@router.get("/daily-loss/{account_id}")
async def get_daily_loss(account_id: str):
    """Get current daily loss"""
    return {
        "account_id": account_id,
        "daily_loss": -150.00,
        "daily_loss_percent": 0.28,
        "max_daily_loss_percent": 5.0,
        "loss_remaining_percent": 4.72,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/drawdown/{account_id}")
async def get_drawdown(account_id: str):
    """Get current drawdown metrics"""
    return {
        "account_id": account_id,
        "current_drawdown": 3.2,
        "max_drawdown": 8.7,
        "max_drawdown_allowed": 10.0,
        "peak_equity": 53219.87,
        "current_equity": 51519.87,
        "timestamp": datetime.utcnow().isoformat()
    }
