"""
Bot Control and Status API Routes
Manages the professional trading bot engine
"""

import asyncio
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from engine.broker_mt5 import MT5Broker
from engine.trading_bot import TradingBot, BotConfig, BotState
import os

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Bot"])

# Global bot instance and state
_bot_instance: Optional[TradingBot] = None
_bot_task: Optional[asyncio.Task] = None
_broker: Optional[MT5Broker] = None
_signals_history: List[Dict] = []
_max_signals_history = 50


class BotConfigUpdate(BaseModel):
    """Request model for updating bot configuration"""
    risk_per_trade: Optional[float] = None
    max_trades_per_day: Optional[int] = None
    max_daily_loss: Optional[float] = None
    max_drawdown: Optional[float] = None
    confluence_threshold: Optional[int] = None
    trading_pairs: Optional[List[str]] = None
    allow_london: Optional[bool] = None
    allow_ny: Optional[bool] = None
    demo_mode: Optional[bool] = None


class BotToggleRequest(BaseModel):
    """Request model for toggle actions"""
    enabled: bool


class BotStatusResponse(BaseModel):
    """Bot status response model"""
    is_running: bool
    broker_status: str
    session: str
    config: Dict[str, Any]
    state: Dict[str, Any]
    recent_signals: List[Dict]
    open_trades: int
    timestamp: str


def get_broker() -> Optional[MT5Broker]:
    """Get or initialize broker connection"""
    global _broker
    if _broker is None:
        try:
            login = int(os.getenv("MT5_LOGIN", "0"))
            password = os.getenv("MT5_PASSWORD", "")
            server = os.getenv("MT5_SERVER", "")
            
            if login and password and server:
                _broker = MT5Broker(login, password, server)
                _broker.connect()
                logger.info("Broker initialized")
        except Exception as e:
            logger.error(f"Error initializing broker: {e}")
    return _broker


def get_or_create_bot() -> Optional[TradingBot]:
    """Get or create bot instance"""
    global _bot_instance
    if _bot_instance is None:
        broker = get_broker()
        if broker and broker.connected:
            config = BotConfig()
            _bot_instance = TradingBot(config, broker)
            logger.info("Bot instance created")
    return _bot_instance


async def _run_bot_background():
    """Run bot in background"""
    global _bot_task
    try:
        bot = get_or_create_bot()
        if bot:
            # Set is_active BEFORE starting the bot
            bot.config.is_active = True
            await bot.start()
    except Exception as e:
        logger.error(f"Error in bot background task: {e}")
    finally:
        _bot_task = None


@router.get("/status")
async def get_bot_status() -> BotStatusResponse:
    """Get current bot status and metrics"""
    global _bot_instance
    
    broker = get_broker()
    bot = _bot_instance
    
    broker_status = "connected" if (broker and broker.connected) else "disconnected"
    is_running = (bot.state.is_running if bot else False)
    
    # Get config and state
    config_dict = {}
    state_dict = {}
    
    if bot:
        config_dict = {
            "is_active": bot.config.is_active,
            "risk_per_trade": bot.config.risk_per_trade,
            "max_trades_per_day": bot.config.max_trades_per_day,
            "max_daily_loss": bot.config.max_daily_loss,
            "max_drawdown": bot.config.max_drawdown,
            "confluence_threshold": bot.config.confluence_threshold,
            "trading_pairs": bot.config.trading_pairs,
            "allow_london": bot.config.allow_london,
            "allow_ny": bot.config.allow_ny,
            "demo_mode": bot.config.demo_mode,
        }
        state_dict = {
            "is_running": bot.state.is_running,
            "trades_today": bot.state.trades_today,
            "daily_pnl": bot.state.daily_pnl,
            "active_trades": bot.state.active_trades,
            "consecutive_losses": bot.state.consecutive_losses,
            "last_signal": bot.state.last_signal,
            "last_signal_time": bot.state.last_signal_time.isoformat() if bot.state.last_signal_time else None,
            "session": bot.state.session,
            "next_session_start": bot.state.next_session_start.isoformat() if bot.state.next_session_start else None,
        }
    
    # Count open trades
    open_trades = 0
    if bot and bot.execution_engine:
        try:
            open_trades = len(bot.execution_engine.get_open_trades())
        except Exception as e:
            logger.error(f"Error counting open trades: {e}")
    
    return BotStatusResponse(
        is_running=is_running,
        broker_status=broker_status,
        session=bot.state.session if bot else "CLOSED",
        config=config_dict,
        state=state_dict,
        recent_signals=list(bot.state.recent_signals.values()) if bot else [],  # Convert dict to list
        open_trades=open_trades,
        timestamp=datetime.utcnow().isoformat()
    )


@router.post("/start")
async def start_bot(background_tasks: BackgroundTasks):
    """Start the trading bot"""
    global _bot_task, _bot_instance
    
    # Check if already running
    if _bot_task and not _bot_task.done():
        raise HTTPException(status_code=400, detail="Bot is already running")
    
    bot = get_or_create_bot()
    if not bot:
        raise HTTPException(status_code=500, detail="Failed to initialize bot")
    
    # Start bot in background
    _bot_task = asyncio.create_task(_run_bot_background())
    
    logger.info("Bot started")
    return {
        "success": True,
        "message": "Bot starting",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.post("/stop")
async def stop_bot():
    """Stop the trading bot"""
    global _bot_instance, _bot_task
    
    if not _bot_instance:
        raise HTTPException(status_code=400, detail="Bot not initialized")
    
    _bot_instance.stop()
    
    # Wait for task to complete
    if _bot_task and not _bot_task.done():
        try:
            await asyncio.wait_for(_bot_task, timeout=5.0)
        except asyncio.TimeoutError:
            _bot_task.cancel()
    
    logger.info("Bot stopped")
    return {
        "success": True,
        "message": "Bot stopped",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.post("/pause")
async def pause_bot():
    """Pause trading (stops new entries, keeps exits)"""
    if not _bot_instance:
        raise HTTPException(status_code=400, detail="Bot not initialized")
    
    _bot_instance.pause()
    logger.info("Bot paused")
    
    return {
        "success": True,
        "message": "Bot paused - new entries blocked",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.post("/resume")
async def resume_bot():
    """Resume trading after pause"""
    if not _bot_instance:
        raise HTTPException(status_code=400, detail="Bot not initialized")
    
    _bot_instance.resume()
    logger.info("Bot resumed")
    
    return {
        "success": True,
        "message": "Bot resumed - trading active",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.post("/kill-switch")
async def activate_kill_switch():
    """Emergency stop - close all positions immediately"""
    if not _bot_instance:
        raise HTTPException(status_code=400, detail="Bot not initialized")
    
    logger.warning("KILL SWITCH ACTIVATED")
    _bot_instance.kill_switch()
    
    return {
        "success": True,
        "message": "Kill switch activated - all positions closed",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/config")
async def get_bot_config() -> Dict[str, Any]:
    """Get current bot configuration"""
    bot = get_or_create_bot()
    if not bot:
        raise HTTPException(status_code=500, detail="Failed to initialize bot")

    return {
        "is_active": bot.config.is_active,
        "risk_per_trade": bot.config.risk_per_trade,
        "max_trades_per_day": bot.config.max_trades_per_day,
        "max_daily_loss": bot.config.max_daily_loss,
        "max_drawdown": bot.config.max_drawdown,
        "confluence_threshold": bot.config.confluence_threshold,
        "trading_pairs": bot.config.trading_pairs,
        "allow_london": bot.config.allow_london,
        "allow_ny": bot.config.allow_ny,
        "demo_mode": bot.config.demo_mode,
    }


@router.post("/config")
async def update_bot_config(request: BotConfigUpdate) -> Dict[str, Any]:
    """Update bot configuration"""
    bot = get_or_create_bot()
    if not bot:
        raise HTTPException(status_code=500, detail="Failed to initialize bot")
    
    # Build update dict from non-None values
    updates = {}
    if request.risk_per_trade is not None:
        updates["risk_per_trade"] = request.risk_per_trade
    if request.max_trades_per_day is not None:
        updates["max_trades_per_day"] = request.max_trades_per_day
    if request.max_daily_loss is not None:
        updates["max_daily_loss"] = request.max_daily_loss
    if request.max_drawdown is not None:
        updates["max_drawdown"] = request.max_drawdown
    if request.confluence_threshold is not None:
        updates["confluence_threshold"] = request.confluence_threshold
    if request.trading_pairs is not None:
        updates["trading_pairs"] = request.trading_pairs
    if request.allow_london is not None:
        updates["allow_london"] = request.allow_london
    if request.allow_ny is not None:
        updates["allow_ny"] = request.allow_ny
    if request.demo_mode is not None:
        updates["demo_mode"] = request.demo_mode
        mode_status = "ENABLED" if request.demo_mode else "DISABLED"
        logger.info(f"[CONFIG] Demo mode {mode_status}")
    
    bot.update_config(**updates)
    
    logger.info(f"Bot config updated: {updates}")
    return {
        "success": True,
        "message": "Configuration updated",
        "updates": updates,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/signals")
async def get_recent_signals(limit: int = 10) -> List[Dict]:
    """Get recent trading signals (one per pair)"""
    global _bot_instance
    
    try:
        if not _bot_instance:
            logger.debug("[SIGNALS ENDPOINT] No bot instance, returning empty list")
            return []
        
        # recent_signals is now a dict {pair: signal_record}
        # Convert to list and limit results
        signals = list(_bot_instance.state.recent_signals.values())
        if limit:
            signals = signals[-limit:]  # Get last N signals
        
        logger.info(f"[SIGNALS ENDPOINT] Returning {len(signals)} signals from {len(_bot_instance.state.recent_signals)} pairs")
        return signals
    except Exception as e:
        logger.error(f"[SIGNALS ENDPOINT] Error: {e}", exc_info=True)
        return []


@router.get("/trades")
async def get_active_trades() -> Dict[str, Any]:
    """Get currently active trades from bot"""
    bot = get_or_create_bot()
    if not bot or not bot.execution_engine:
        return {"count": 0, "trades": [], "timestamp": datetime.utcnow().isoformat()}
    
    try:
        trades = bot.execution_engine.get_open_trades()
        return {
            "count": len(trades),
            "trades": trades,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting trades: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/trades/closed")
async def get_closed_trades(limit: int = 20) -> Dict[str, Any]:
    """Get recently closed trades"""
    bot = get_or_create_bot()
    if not bot or not bot.execution_engine:
        return {"count": 0, "trades": [], "timestamp": datetime.utcnow().isoformat()}
    
    try:
        # Force sync closed trades from MT5 before returning
        closed_list = bot.execution_engine.sync_closed_trades()
        if closed_list:
            logger.info(f"[CLOSED-TRADES-API] Just synced {len(closed_list)} closed trades: {closed_list}")
        
        trades = bot.execution_engine.get_closed_trades(limit)
        return {
            "count": len(trades),
            "trades": trades,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting closed trades: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/trades/{ticket}/close")
async def close_trade(ticket: int) -> Dict[str, Any]:
    """Close a specific trade by ticket number"""
    logger.info(f"[API] Close trade endpoint called for ticket {ticket}")
    
    bot = get_or_create_bot()
    if not bot or not bot.execution_engine:
        logger.error(f"[API] Bot or execution engine not available")
        raise HTTPException(status_code=400, detail="Bot not initialized")
    
    try:
        # Get open trades to verify it exists
        logger.info(f"[API] Fetching open trades to verify ticket {ticket} exists")
        trades = bot.execution_engine.get_open_trades()
        trade_exists = any(t.get('ticket') == ticket for t in trades)
        
        logger.info(f"[API] Trade exists check: {trade_exists}, total trades: {len(trades)}")
        if not trade_exists:
            logger.warning(f"[API] Trade {ticket} not found in open trades")
            logger.info(f"[API] Available tickets: {[t.get('ticket') for t in trades]}")
            raise HTTPException(status_code=404, detail=f"Trade {ticket} not found")
        
        # Close the position
        logger.info(f"[API] Calling execution_engine.close_position({ticket})")
        success, message = bot.execution_engine.close_position(ticket)
        
        logger.info(f"[API] Close result: success={success}, message={message}")
        
        if success:
            logger.info(f"[API] Trade {ticket} closed successfully: {message}")
            return {
                "success": True,
                "message": message,
                "ticket": ticket,
                "timestamp": datetime.utcnow().isoformat()
            }
        else:
            logger.warning(f"[API] Failed to close trade {ticket}: {message}")
            raise HTTPException(status_code=500, detail=f"Failed to close trade: {message}")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API] Exception closing trade {ticket}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/session-info")
async def get_session_info() -> Dict[str, Any]:
    """Get current session information"""
    bot = get_or_create_bot()
    if not bot:
        return {"session": "CLOSED", "is_trading": False}
    
    try:
        info = bot.session_filter.get_session_info()
        return info
    except Exception as e:
        logger.error(f"Error getting session info: {e}")
        raise HTTPException(status_code=500, detail=str(e))
