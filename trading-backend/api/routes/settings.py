"""
Settings Management API Routes
Configuration, preferences, and bot controls
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime
from typing import Literal, Dict, Any
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Settings"])

# ============================================================================
# Data Models
# ============================================================================

class SettingsConfig(BaseModel):
    """Trading settings configuration"""
    riskPercentage: float  # 0.1-5%
    rrRatio: float  # Risk/Reward ratio
    maxTradesPerDay: int  # 1-50
    sessionFilter: Literal['all', 'london', 'ny', 'asia']
    strategyType: Literal['confluence', 'multiframe', 'breakout']
    botEnabled: bool
    stopLossType: Literal['fixed', 'atr', 'trailing']
    takeProfitMultiplier: float
    spreadThreshold: float  # Max spread in pips
    slippageThreshold: float  # Max slippage in pips
    latencyThreshold: float  # Max latency in ms


class BotControlRequest(BaseModel):
    """Bot enable/disable request"""
    enabled: bool


# ============================================================================
# In-Memory Storage (in production, use database)
# ============================================================================

_settings_store: Dict[str, SettingsConfig] = {}


# ============================================================================
# Settings Endpoints
# ============================================================================

@router.get("/")
async def get_settings():
    """
    Get current trading settings
    
    Returns all configuration parameters
    """
    try:
        # In production, fetch from database per account
        account_id = "default"
        
        if account_id not in _settings_store:
            # Return defaults
            default_settings = SettingsConfig(
                riskPercentage=1.0,
                rrRatio=1.5,
                maxTradesPerDay=10,
                sessionFilter='all',
                strategyType='confluence',
                botEnabled=False,
                stopLossType='atr',
                takeProfitMultiplier=2.0,
                spreadThreshold=5.0,
                slippageThreshold=2.0,
                latencyThreshold=200,
            )
            return default_settings.dict()
        
        return _settings_store[account_id].dict()
    except Exception as e:
        logger.error(f"[ERR] Error getting settings: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.post("/")
async def update_settings(settings: SettingsConfig):
    """
    Update trading settings
    
    Validates all parameters and applies immediately
    """
    try:
        # Validate ranges
        if not 0.1 <= settings.riskPercentage <= 5:
            raise HTTPException(400, "Risk must be between 0.1% and 5%")
        
        if not 1 <= settings.rrRatio <= 5:
            raise HTTPException(400, "R/R ratio must be between 1:1 and 1:5")
        
        if not 1 <= settings.maxTradesPerDay <= 50:
            raise HTTPException(400, "Max trades must be between 1 and 50")
        
        if not 1 <= settings.takeProfitMultiplier <= 5:
            raise HTTPException(400, "TP multiplier must be between 1x and 5x")
        
        if not 1 <= settings.spreadThreshold <= 20:
            raise HTTPException(400, "Spread threshold must be between 1 and 20 pips")
        
        # Save settings
        account_id = "default"
        _settings_store[account_id] = settings
        
        logger.info(
            f"[CONF] Settings updated: Risk={settings.riskPercentage}%, "
            f"RR={settings.rrRatio}, MaxTrades={settings.maxTradesPerDay}, "
            f"Strategy={settings.strategyType}"
        )
        
        return {
            "status": "success",
            "message": "Settings saved",
            "settings": settings.dict(),
            "timestamp": datetime.utcnow().isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[ERR] Error updating settings: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.post("/reset")
async def reset_settings():
    """
    Reset settings to defaults
    """
    try:
        account_id = "default"
        if account_id in _settings_store:
            del _settings_store[account_id]
        
        logger.info("[RESET] Settings reset to defaults")
        
        return {
            "status": "success",
            "message": "Settings reset to defaults"
        }
    except Exception as e:
        logger.error(f"[ERR] Error resetting settings: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Bot Control Endpoints
# ============================================================================

@router.post("/bot/toggle")
async def toggle_bot(request: BotControlRequest):
    """
    Enable or disable the trading bot
    """
    try:
        account_id = "default"
        
        # Get current settings or create default
        if account_id not in _settings_store:
            _settings_store[account_id] = SettingsConfig(
                riskPercentage=1.0,
                rrRatio=1.5,
                maxTradesPerDay=10,
                sessionFilter='all',
                strategyType='confluence',
                botEnabled=request.enabled,
                stopLossType='atr',
                takeProfitMultiplier=2.0,
                spreadThreshold=5.0,
                slippageThreshold=2.0,
                latencyThreshold=200,
            )
        else:
            _settings_store[account_id].botEnabled = request.enabled
        
        status_text = "[RUN] RUNNING" if request.enabled else "[STOP] STOPPED"
        logger.info(f"[BOT] Bot {status_text}")
        
        return {
            "status": "success",
            "message": f"Bot {'enabled' if request.enabled else 'disabled'}",
            "bot_enabled": request.enabled,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"[ERR] Error toggling bot: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/bot/status")
async def get_bot_status():
    """Get current bot status"""
    try:
        account_id = "default"
        
        if account_id not in _settings_store:
            return {"bot_enabled": False, "status": "STOPPED"}
        
        enabled = _settings_store[account_id].botEnabled
        return {
            "bot_enabled": enabled,
            "status": "RUNNING" if enabled else "STOPPED"
        }
    except Exception as e:
        logger.error(f"[ERR] Error getting bot status: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))
