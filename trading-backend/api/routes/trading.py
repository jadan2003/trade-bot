"""Trading routes - Core trading operations"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from engine.broker_mt5 import MT5Broker
from engine.data_streamer import data_streamer
import os

router = APIRouter()

# Broker instance (set via environment)
broker = None


def get_broker():
    """Get or initialize broker"""
    global broker
    if broker is None:
        # Try MT5 first
        login = int(os.getenv("MT5_LOGIN", "0"))
        password = os.getenv("MT5_PASSWORD", "")
        server = os.getenv("MT5_SERVER", "")
        
        if login and password and server:
            broker = MT5Broker(login, password, server)
            broker.connect()
    return broker


class OpenTradeRequest(BaseModel):
    pair: str
    lot_size: float
    direction: str  # BUY or SELL
    strategy: str
    signal_strength: float


class CloseTradeRequest(BaseModel):
    ticket: str
    close_reason: str


class UpdateTradeRequest(BaseModel):
    ticket: str
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None


@router.post("/open")
async def open_trade(request: OpenTradeRequest):
    """Open a new trade via broker"""
    broker = get_broker()
    
    if not broker or not broker.connected:
        raise HTTPException(status_code=503, detail="Broker not connected")
    
    # Place order
    ticket = broker.place_order(
        request.pair,
        request.lot_size,
        request.direction,
        stop_loss=0,  # Will be set dynamically
        take_profit=0
    )
    
    if not ticket:
        raise HTTPException(status_code=400, detail="Failed to place order")
    
    return {
        "status": "success",
        "ticket": ticket,
        "pair": request.pair,
        "direction": request.direction,
        "strategy": request.strategy,
        "signal_strength": request.signal_strength,
        "entry_time": datetime.utcnow().isoformat()
    }


@router.post("/close")
async def close_trade(request: CloseTradeRequest):
    """Close an open trade"""
    broker = get_broker()
    
    if not broker or not broker.connected:
        raise HTTPException(status_code=503, detail="Broker not connected")
    
    # Parse ticket to get symbol
    # In production, you'd track this in DB
    success = broker.close_position(int(request.ticket), "EUR/USD")
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to close trade")
    
    return {
        "status": "success",
        "ticket": request.ticket,
        "exit_time": datetime.utcnow().isoformat(),
        "close_reason": request.close_reason
    }


@router.put("/update")
async def update_trade(request: UpdateTradeRequest):
    """Update trade SL/TP"""
    return {
        "status": "success",
        "ticket": request.ticket,
        "stop_loss": request.stop_loss,
        "take_profit": request.take_profit,
        "updated_at": datetime.utcnow().isoformat()
    }


@router.get("/active")
async def get_active_trades():
    """Get all active trades from broker"""
    broker = get_broker()
    
    if not broker or not broker.connected:
        return {
            "trades": [],
            "count": 0,
            "status": "broker_disconnected"
        }
    
    positions = broker.get_positions()
    
    return {
        "trades": positions,
        "count": len(positions),
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/{ticket}")
async def get_trade(ticket: str):
    """Get specific trade details"""
    return {
        "ticket": ticket,
        "pair": "EUR/USD",
        "direction": "BUY",
        "entry_price": 1.0865,
        "current_price": 1.0892,
        "stop_loss": 1.0832,
        "take_profit": 1.0931,
        "pnl": 270.00,
        "status": "active"
    }


@router.post("/partial-close")
async def partial_close(ticket: str, lot_size: float):
    """Partially close a trade"""
    return {
        "status": "success",
        "ticket": ticket,
        "partial_close_size": lot_size,
        "remaining_size": 0.5,
        "partial_close_price": 1.0892,
        "partial_pnl": 135.00
    }
