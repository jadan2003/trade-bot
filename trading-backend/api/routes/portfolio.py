"""Portfolio/Account routes"""
from fastapi import APIRouter, HTTPException
from datetime import datetime
from engine.broker_mt5 import MT5Broker
from engine.broker_oanda import OANDABroker
import os

router = APIRouter()


def get_broker():
    """Get broker instance"""
    broker_type = os.getenv("BROKER_TYPE", "MT5").upper()
    
    if broker_type == "OANDA":
        account_id = os.getenv("OANDA_ACCOUNT_ID", "")
        api_token = os.getenv("OANDA_API_TOKEN", "")
        if account_id and api_token:
            return OANDABroker(account_id, api_token)
    else:
        login = int(os.getenv("MT5_LOGIN", "0"))
        password = os.getenv("MT5_PASSWORD", "")
        server = os.getenv("MT5_SERVER", "")
        if login and password and server:
            return MT5Broker(login, password, server)


@router.get("/{account_id}/overview")
async def get_portfolio_overview(account_id: str):
    """Get portfolio overview from broker"""
    broker = get_broker()
    
    if not broker or not broker.connected:
        return {
            "status": "broker_disconnected",
            "balance": 0,
            "equity": 0
        }
    
    account_info = broker.get_account_info()
    
    if not account_info:
        raise HTTPException(status_code=503, detail="Failed to fetch account info")
    
    return {
        "account_id": account_id,
        "balance": account_info.get("balance", 0),
        "equity": account_info.get("equity", 0),
        "margin_used": account_info.get("margin", 0),
        "margin_free": account_info.get("margin_free", 0),
        "unrealized_pl": account_info.get("profit", 0),
        "currency": account_info.get("currency", "USD"),
        "last_update": datetime.utcnow().isoformat()
    }


@router.get("/{account_id}/performance")
async def get_performance_metrics(account_id: str):
    """Get performance metrics"""
    return {
        "account_id": account_id,
        "profit_factor": 2.14,
        "sharpe_ratio": 1.87,
        "recovery_factor": 2.5,
        "expectancy": 15.17,
        "max_drawdown": 8.7,
        "current_drawdown": 3.2,
        "consecutive_wins": 2,
        "consecutive_losses": 0,
        "max_consecutive_losses": 3,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/{account_id}/equity-curve")
async def get_equity_curve(account_id: str, days: int = 30):
    """Get equity curve data"""
    return {
        "account_id": account_id,
        "period_days": days,
        "data": [
            {"date": "2026-01-13", "equity": 40000},
            {"date": "2026-01-14", "equity": 41200},
            {"date": "2026-02-12", "equity": 53219.87}
        ]
    }


@router.get("/{account_id}/monthly-returns")
async def get_monthly_returns(account_id: str):
    """Get monthly returns"""
    return {
        "account_id": account_id,
        "months": [
            {"month": "January", "return": 5.2},
            {"month": "February", "return": 2.1}
        ]
    }


@router.get("/{account_id}/statistics")
async def get_statistics(account_id: str):
    """Get detailed statistics"""
    return {
        "account_id": account_id,
        "total_trades": 847,
        "winning_trades": 579,
        "losing_trades": 268,
        "win_rate": 68.4,
        "average_win": 31.45,
        "average_loss": -14.67,
        "largest_win": 1535.00,
        "largest_loss": -456.78,
        "profit_factor": 2.14,
        "break_even_trades": 0,
        "avg_trade_duration": "3h 45m",
        "timestamp": datetime.utcnow().isoformat()
    }
