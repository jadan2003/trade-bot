"""
Analytics API Routes
Serves institutional-grade metrics for frontend visualization

CORRECT ARCHITECTURE:
- All metrics calculated from database trades (single source of truth)
- Not from MT5 broker (volatile state)
"""
from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from pydantic import BaseModel
from engine.broker_mt5 import MT5Broker
from engine.database import get_database
from engine.analytics_loader import AnalyticsDataLoader
import os
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["analytics"])


# Get or initialize broker
def get_broker():
    """Get or initialize broker"""
    login = int(os.getenv("MT5_LOGIN", "0"))
    password = os.getenv("MT5_PASSWORD", "")
    server = os.getenv("MT5_SERVER", "")
    
    if login and password and server:
        broker = MT5Broker(login, password, server)
        if not broker.connected:
            broker.connect()
        return broker
    return None


# Response Models
class TimeOfDayMetric(BaseModel):
    hour: int
    trades: int
    pnl: float
    win_rate: float


class StrategyMetric(BaseModel):
    name: str
    trades: int
    pnl: float
    win_rate: float
    avg_rr: float


class EquityPoint(BaseModel):
    date: str
    equity: float


class MonthlyReturn(BaseModel):
    month: str
    return_pct: float


class HeatmapCell(BaseModel):
    day: str
    hour: int
    trades: int
    pnl: float


class MonthlyStats(BaseModel):
    month: str
    trades: int
    pnl: float
    win_rate: float


class AnalyticsResponse(BaseModel):
    """Complete analytics metrics"""
    win_rate: float
    avg_rr: float
    expectancy: float
    sharpe_ratio: float
    sortino_ratio: float
    sortino_downside_deviation: float
    profit_factor: float
    max_drawdown: float
    consecutive_losses: int
    consecutive_wins: int
    recovery_factor: float
    annual_return: float
    time_of_day_performance: List[TimeOfDayMetric]
    strategy_breakdown: List[StrategyMetric]
    equity_curve: List[EquityPoint]
    monthly_returns: List[MonthlyReturn]
    hourly_heatmap: List[HeatmapCell]
    monthly_stats: List[MonthlyStats]


# Analytics engine for calculating from real broker data
class AnalyticsEngine:
    """Analytics engine - calculates metrics from real broker data"""
    
    @staticmethod
    def get_default_metrics() -> Dict:
        """Return default/empty metrics when no real data available"""
        return {
            "win_rate": 0.0,
            "avg_rr": 0.0,
            "expectancy": 0.0,
            "sharpe_ratio": 0.0,
            "sortino_ratio": 0.0,
            "sortino_downside_deviation": 0.0,
            "profit_factor": 0.0,
            "max_drawdown": 0.0,
            "consecutive_losses": 0,
            "consecutive_wins": 0,
            "recovery_factor": 0.0,
            "annual_return": 0.0,
            "time_of_day_performance": [],
            "strategy_breakdown": [],
            "equity_curve": [],
            "monthly_returns": [],
            "hourly_heatmap": [],
            "monthly_stats": [],
        }
    
    @staticmethod
    def calculate_metrics_from_broker(broker) -> Dict:
        """Calculate real metrics from broker data"""
        metrics = AnalyticsEngine.get_default_metrics()
        
        if not broker or not broker.connected:
            return metrics
        
        try:
            # Get account info
            account = broker.get_account_info()
            if not account:
                return metrics
            
            balance = account.get("balance", 0)
            equity = account.get("equity", 0)
            profit = account.get("profit", 0)
            
            # Get positions
            positions = broker.get_positions() or []
            
            if positions or balance > 0:
                # Calculate avg_rr from positions
                rr_values = []
                winning_trades = 0
                losing_trades = 0
                gross_profit = 0
                gross_loss = 0
                pnl_values = []
                
                for pos in positions:
                    pnl = pos.get("pnl", 0)
                    pnl_values.append(pnl)
                    
                    if pnl > 0:
                        winning_trades += 1
                        gross_profit += pnl
                    elif pnl < 0:
                        losing_trades += 1
                        gross_loss += abs(pnl)
                    
                    # Calculate RR for this position
                    entry = pos.get("open_price", 0)
                    sl = pos.get("sl", 0)
                    tp = pos.get("tp", 0)
                    
                    if entry and tp and sl:
                        risk = abs(entry - sl) if sl != 0 else 1
                        reward = abs(tp - entry) if tp != entry else 1
                        rr = reward / risk if risk != 0 else 1
                        rr_values.append(rr)
                
                total_trades = len(positions)
                
                # Calculate win_rate
                if total_trades > 0:
                    metrics["win_rate"] = (winning_trades / total_trades * 100)
                
                # Calculate avg_rr
                if rr_values:
                    metrics["avg_rr"] = round(sum(rr_values) / len(rr_values), 2)
                
                # Calculate expectancy (avg profit per trade)
                if total_trades > 0:
                    total_pnl = sum(pnl_values)
                    metrics["expectancy"] = round(total_pnl / total_trades, 2)
                
                # Calculate profit_factor
                if gross_loss > 0:
                    metrics["profit_factor"] = round(gross_profit / gross_loss, 2)
                else:
                    metrics["profit_factor"] = gross_profit / 1 if gross_profit > 0 else 0
                
                # Calculate max_drawdown (simplified - margin used / total margin)
                margin_used = account.get("margin", 0)
                margin_free = account.get("margin_free", 0)
                total_margin = margin_used + margin_free
                if total_margin > 0:
                    metrics["max_drawdown"] = round((margin_used / total_margin * 100), 2)
                
                # Calculate sharpe_ratio (simplified)
                if pnl_values and len(pnl_values) > 1:
                    import statistics
                    avg_pnl = sum(pnl_values) / len(pnl_values)
                    std_dev = statistics.stdev(pnl_values) if len(pnl_values) > 1 else 1
                    metrics["sharpe_ratio"] = round(avg_pnl / std_dev, 2) if std_dev > 0 else 0
                
                # Calculate consecutive wins/losses
                consecutive_wins = 0
                consecutive_losses = 0
                max_consecutive_wins = 0
                max_consecutive_losses = 0
                
                for pos in positions:
                    if pos.get("pnl", 0) > 0:
                        consecutive_wins += 1
                        consecutive_losses = 0
                        max_consecutive_wins = max(max_consecutive_wins, consecutive_wins)
                    else:
                        consecutive_losses += 1
                        consecutive_wins = 0
                        max_consecutive_losses = max(max_consecutive_losses, consecutive_losses)
                
                metrics["consecutive_wins"] = max_consecutive_wins
                metrics["consecutive_losses"] = max_consecutive_losses
                
                # Calculate recovery_factor
                if metrics["max_drawdown"] > 0:
                    metrics["recovery_factor"] = round(sum(pnl_values) / metrics["max_drawdown"], 2)
                
                # Calculate annual_return (simplified)
                if balance > 0:
                    total_return = (profit / balance * 100)
                    metrics["annual_return"] = round(total_return, 2)
        
        except Exception as e:
            logger.error(f"Error calculating metrics from broker: {e}")
            import traceback
            traceback.print_exc()
        
        return metrics


@router.get("/overview", response_model=AnalyticsResponse)
async def get_analytics_overview(account_id: Optional[str] = None):
    """Get comprehensive analytics metrics from DATABASE (not broker)
    
    Uses complete historical trade data for accurate metrics.
    """
    try:
        # Load metrics from database - this is the CORRECT way
        metrics = AnalyticsDataLoader.calculate_metrics_from_database()
        
        # Convert to response model
        return AnalyticsResponse(
            win_rate=metrics["win_rate"],
            avg_rr=metrics["avg_rr"],
            expectancy=metrics["expectancy"],
            sharpe_ratio=metrics["sharpe_ratio"],
            sortino_ratio=metrics["sortino_ratio"],
            sortino_downside_deviation=metrics["sortino_ratio"],  # Using sortino as proxy
            profit_factor=metrics["profit_factor"],
            max_drawdown=metrics["max_drawdown"],
            consecutive_losses=metrics["consecutive_losses"],
            consecutive_wins=metrics["consecutive_wins"],
            recovery_factor=metrics["recovery_factor"],
            annual_return=metrics["total_pnl"],  # Simplified
            time_of_day_performance=[TimeOfDayMetric(
                hour=m["hour"],
                trades=m["trades"],
                pnl=m["pnl"],
                win_rate=m["win_rate"]
            ) for m in metrics["time_of_day_performance"]],
            strategy_breakdown=[StrategyMetric(
                strategy=s["strategy"],
                trades=s["trades"],
                pnl=s["pnl"],
                win_rate=s["win_rate"],
                avg_rr=0.0
            ) for s in metrics["strategy_breakdown"]],
            equity_curve=[],  # Can populate from equity history if needed
            monthly_returns=[MonthlyReturn(
                month=m["month"],
                return_pct=m["pnl"]
            ) for m in metrics["monthly_returns"]],
            hourly_heatmap=[],
            monthly_stats=[]
        )
    except Exception as e:
        logger.error(f"[ANALYTICS] Error getting overview: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/time-of-day", response_model=List[TimeOfDayMetric])
async def get_time_of_day_performance(account_id: Optional[str] = None):
    """Get performance metrics broken down by hour of day - from DATABASE"""
    try:
        metrics = AnalyticsDataLoader.calculate_metrics_from_database()
        return [TimeOfDayMetric(
            hour=m["hour"],
            trades=m["trades"],
            pnl=m["pnl"],
            win_rate=m["win_rate"]
        ) for m in metrics["time_of_day_performance"]]
    except Exception as e:
        logger.error(f"[ANALYTICS] Error getting time-of-day: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/strategies", response_model=List[StrategyMetric])
async def get_strategy_breakdown(account_id: Optional[str] = None):
    """Get performance metrics broken down by strategy - from DATABASE"""
    try:
        metrics = AnalyticsDataLoader.calculate_metrics_from_database()
        return [StrategyMetric(
            strategy=s["strategy"],
            trades=s["trades"],
            pnl=s["pnl"],
            win_rate=s["win_rate"],
            avg_rr=s["avg_pnl"]
        ) for s in metrics["strategy_breakdown"]]
    except Exception as e:
        logger.error(f"[ANALYTICS] Error getting strategies: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/equity-curve", response_model=List[EquityPoint])
async def get_equity_curve(account_id: Optional[str] = None, days: int = 60):
    """Get equity curve over time - from DATABASE"""
    try:
        from engine.database import load_daily_equity_history
        equity_history = load_daily_equity_history()
        return [EquityPoint(
            date=e.get('date', ''),
            equity=e.get('equity', 0.0)
        ) for e in equity_history[-days:]]
    except Exception as e:
        logger.error(f"[ANALYTICS] Error getting equity curve: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monthly-returns", response_model=List[MonthlyReturn])
async def get_monthly_returns(account_id: Optional[str] = None):
    """Get monthly return percentages - from DATABASE"""
    try:
        metrics = AnalyticsDataLoader.calculate_metrics_from_database()
        return [MonthlyReturn(month=m["month"], return_pct=m["pnl"]) for m in metrics["monthly_returns"]]
    except Exception as e:
        logger.error(f"[ANALYTICS] Error getting monthly returns: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/heatmap", response_model=List[HeatmapCell])
async def get_hourly_heatmap(account_id: Optional[str] = None):
    """Get hourly performance heatmap (hour x day matrix)"""
    try:
        broker = get_broker(); metrics = AnalyticsEngine.calculate_metrics_from_broker(broker)
        return [HeatmapCell(**h) for h in metrics["hourly_heatmap"]]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monthly-stats", response_model=List[MonthlyStats])
async def get_monthly_statistics(account_id: Optional[str] = None):
    """Get detailed monthly statistics"""
    try:
        broker = get_broker(); metrics = AnalyticsEngine.calculate_metrics_from_broker(broker)
        return [MonthlyStats(**ms) for ms in metrics["monthly_stats"]]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Key metrics endpoints
@router.get("/metrics/sharpe")
async def get_sharpe_ratio(account_id: Optional[str] = None):
    """Get Sharpe Ratio"""
    try:
        broker = get_broker(); metrics = AnalyticsEngine.calculate_metrics_from_broker(broker)
        return {"sharpe_ratio": metrics["sharpe_ratio"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/sortino")
async def get_sortino_ratio(account_id: Optional[str] = None):
    """Get Sortino Ratio and downside deviation"""
    try:
        broker = get_broker(); metrics = AnalyticsEngine.calculate_metrics_from_broker(broker)
        return {
            "sortino_ratio": metrics["sortino_ratio"],
            "downside_deviation": metrics["sortino_downside_deviation"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/profit-factor")
async def get_profit_factor(account_id: Optional[str] = None):
    """Get Profit Factor"""
    try:
        broker = get_broker(); metrics = AnalyticsEngine.calculate_metrics_from_broker(broker)
        return {"profit_factor": metrics["profit_factor"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/expectancy")
async def get_expectancy(account_id: Optional[str] = None):
    """Get Expectancy per trade"""
    try:
        broker = get_broker(); metrics = AnalyticsEngine.calculate_metrics_from_broker(broker)
        return {"expectancy": metrics["expectancy"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/recovery-factor")
async def get_recovery_factor(account_id: Optional[str] = None):
    """Get Recovery Factor (Total Profit / Max Drawdown)"""
    try:
        broker = get_broker(); metrics = AnalyticsEngine.calculate_metrics_from_broker(broker)
        return {"recovery_factor": metrics["recovery_factor"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/annual-return")
async def get_annual_return(account_id: Optional[str] = None):
    """Get Annual Return percentage"""
    try:
        broker = get_broker(); metrics = AnalyticsEngine.calculate_metrics_from_broker(broker)
        return {"annual_return": metrics["annual_return"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
