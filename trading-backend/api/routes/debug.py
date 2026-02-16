"""Debug endpoint to verify MT5 data"""
from fastapi import APIRouter
from engine.broker_mt5 import MT5Broker
import os
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Debug"])

@router.get("/broker-status")
async def debug_broker_status():
    """Check what the broker is actually returning"""
    login = int(os.getenv("MT5_LOGIN", "0"))
    password = os.getenv("MT5_PASSWORD", "")
    server = os.getenv("MT5_SERVER", "")
    
    broker = MT5Broker(login, password, server)
    connected = broker.connect()
    
    if not connected:
        return {"error": "Broker not connected", "login": login, "server": server}
    
    account = broker.get_account_info()
    positions = broker.get_positions()
    
    return {
        "broker_connected": broker.connected,
        "login": login,
        "server": server,
        "account_info": account,
        "positions": positions,
        "num_positions": len(positions) if positions else 0
    }
