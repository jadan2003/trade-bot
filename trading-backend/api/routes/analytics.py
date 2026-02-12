"""
Analytics API Routes
Serves institutional-grade metrics for frontend visualization
"""
from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from pydantic import BaseModel

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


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


# Mock analytics engine instance
# In production, this would be injected from broker connection
class MockAnalyticsEngine:
    """Mock engine for demo purposes"""
    
    @staticmethod
    def get_mock_metrics() -> Dict:
        """Generate realistic mock metrics"""
        return {
            "win_rate": 68.4,
            "avg_rr": 2.3,
            "expectancy": 145.32,
            "sharpe_ratio": 1.87,
            "sortino_ratio": 2.34,
            "sortino_downside_deviation": 0.0856,
            "profit_factor": 2.14,
            "max_drawdown": 8.7,
            "consecutive_losses": 3,
            "consecutive_wins": 7,
            "recovery_factor": 4.2,
            "annual_return": 142.5,
            "time_of_day_performance": [
                {"hour": 7, "trades": 24, "pnl": 3450.00, "win_rate": 70.8},
                {"hour": 8, "trades": 31, "pnl": 5230.00, "win_rate": 74.2},
                {"hour": 9, "trades": 28, "pnl": 4120.00, "win_rate": 71.4},
                {"hour": 10, "trades": 26, "pnl": 3890.00, "win_rate": 69.2},
                {"hour": 11, "trades": 19, "pnl": 2340.00, "win_rate": 63.2},
                {"hour": 13, "trades": 22, "pnl": 1840.00, "win_rate": 59.1},
                {"hour": 14, "trades": 18, "pnl": 1230.00, "win_rate": 55.6},
                {"hour": 15, "trades": 20, "pnl": 2100.00, "win_rate": 60.0},
                {"hour": 16, "trades": 15, "pnl": 890.00, "win_rate": 53.3},
                {"hour": 17, "trades": 12, "pnl": 340.00, "win_rate": 41.7},
                {"hour": 18, "trades": 8, "pnl": -120.00, "win_rate": 37.5},
                {"hour": 19, "trades": 5, "pnl": -340.00, "win_rate": 20.0},
            ],
            "strategy_breakdown": [
                {"name": "Breakout + Pullback", "trades": 245, "pnl": 18540.00, "win_rate": 71.4, "avg_rr": 2.5},
                {"name": "Trend Continuation", "trades": 189, "pnl": 14230.00, "win_rate": 68.3, "avg_rr": 2.2},
                {"name": "Structure Break", "trades": 156, "pnl": 11850.00, "win_rate": 64.1, "avg_rr": 2.1},
                {"name": "Reversal", "trades": 102, "pnl": 5340.00, "win_rate": 58.8, "avg_rr": 1.8},
                {"name": "Range Bounce", "trades": 88, "pnl": 3120.00, "win_rate": 51.1, "avg_rr": 1.5},
            ],
            "equity_curve": [
                {"date": "Jan 01", "equity": 50000.0},
                {"date": "Jan 08", "equity": 51200.0},
                {"date": "Jan 15", "equity": 52450.0},
                {"date": "Jan 22", "equity": 51890.0},
                {"date": "Jan 29", "equity": 53200.0},
                {"date": "Feb 05", "equity": 54100.0},
                {"date": "Feb 12", "equity": 56300.0},
                {"date": "Feb 19", "equity": 55800.0},
                {"date": "Feb 26", "equity": 57600.0},
                {"date": "Mar 05", "equity": 59200.0},
                {"date": "Mar 12", "equity": 60450.0},
                {"date": "Mar 19", "equity": 62100.0},
            ],
            "monthly_returns": [
                {"month": "Jan", "return_pct": 5.2},
                {"month": "Feb", "return_pct": 8.1},
                {"month": "Mar", "return_pct": 4.9},
                {"month": "Apr", "return_pct": 6.7},
                {"month": "May", "return_pct": 3.4},
                {"month": "Jun", "return_pct": 7.2},
            ],
            "hourly_heatmap": [
                {"day": "Mon", "hour": 7, "trades": 5, "pnl": 850.0},
                {"day": "Mon", "hour": 8, "trades": 7, "pnl": 1250.0},
                {"day": "Mon", "hour": 9, "trades": 6, "pnl": 980.0},
                {"day": "Tue", "hour": 7, "trades": 4, "pnl": 720.0},
                {"day": "Tue", "hour": 8, "trades": 6, "pnl": 1100.0},
                {"day": "Tue", "hour": 9, "trades": 5, "pnl": 840.0},
                {"day": "Wed", "hour": 7, "trades": 5, "pnl": 920.0},
                {"day": "Wed", "hour": 8, "trades": 6, "pnl": 1200.0},
                {"day": "Wed", "hour": 9, "trades": 6, "pnl": 1050.0},
                {"day": "Thu", "hour": 7, "trades": 5, "pnl": 780.0},
                {"day": "Thu", "hour": 8, "trades": 6, "pnl": 1140.0},
                {"day": "Thu", "hour": 9, "trades": 5, "pnl": 920.0},
                {"day": "Fri", "hour": 7, "trades": 5, "pnl": 180.0},
                {"day": "Fri", "hour": 8, "trades": 6, "pnl": 540.0},
                {"day": "Fri", "hour": 9, "trades": 6, "pnl": 310.0},
            ],
            "monthly_stats": [
                {"month": "Jan", "trades": 142, "pnl": 8540.0, "win_rate": 66.2},
                {"month": "Feb", "trades": 156, "pnl": 12340.0, "win_rate": 68.6},
                {"month": "Mar", "trades": 149, "pnl": 9230.0, "win_rate": 67.1},
                {"month": "Apr", "trades": 165, "pnl": 14120.0, "win_rate": 70.3},
                {"month": "May", "trades": 138, "pnl": 5890.0, "win_rate": 62.3},
                {"month": "Jun", "trades": 171, "pnl": 16340.0, "win_rate": 72.5},
            ],
        }


@router.get("/overview", response_model=AnalyticsResponse)
async def get_analytics_overview(account_id: Optional[str] = None):
    """Get comprehensive analytics metrics for account"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        
        # Convert to response model
        return AnalyticsResponse(
            win_rate=metrics["win_rate"],
            avg_rr=metrics["avg_rr"],
            expectancy=metrics["expectancy"],
            sharpe_ratio=metrics["sharpe_ratio"],
            sortino_ratio=metrics["sortino_ratio"],
            sortino_downside_deviation=metrics["sortino_downside_deviation"],
            profit_factor=metrics["profit_factor"],
            max_drawdown=metrics["max_drawdown"],
            consecutive_losses=metrics["consecutive_losses"],
            consecutive_wins=metrics["consecutive_wins"],
            recovery_factor=metrics["recovery_factor"],
            annual_return=metrics["annual_return"],
            time_of_day_performance=[TimeOfDayMetric(**m) for m in metrics["time_of_day_performance"]],
            strategy_breakdown=[StrategyMetric(**s) for s in metrics["strategy_breakdown"]],
            equity_curve=[EquityPoint(**e) for e in metrics["equity_curve"]],
            monthly_returns=[MonthlyReturn(month=m["month"], return_pct=m["return_pct"]) for m in metrics["monthly_returns"]],
            hourly_heatmap=[HeatmapCell(**h) for h in metrics["hourly_heatmap"]],
            monthly_stats=[MonthlyStats(**ms) for ms in metrics["monthly_stats"]],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/time-of-day", response_model=List[TimeOfDayMetric])
async def get_time_of_day_performance(account_id: Optional[str] = None):
    """Get performance metrics broken down by hour of day"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return [TimeOfDayMetric(**m) for m in metrics["time_of_day_performance"]]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/strategies", response_model=List[StrategyMetric])
async def get_strategy_breakdown(account_id: Optional[str] = None):
    """Get performance metrics broken down by strategy"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return [StrategyMetric(**s) for s in metrics["strategy_breakdown"]]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/equity-curve", response_model=List[EquityPoint])
async def get_equity_curve(account_id: Optional[str] = None, days: int = 60):
    """Get equity curve over time"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return [EquityPoint(**e) for e in metrics["equity_curve"]]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monthly-returns", response_model=List[MonthlyReturn])
async def get_monthly_returns(account_id: Optional[str] = None):
    """Get monthly return percentages"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return [MonthlyReturn(month=m["month"], return_pct=m["return_pct"]) for m in metrics["monthly_returns"]]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/heatmap", response_model=List[HeatmapCell])
async def get_hourly_heatmap(account_id: Optional[str] = None):
    """Get hourly performance heatmap (hour x day matrix)"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return [HeatmapCell(**h) for h in metrics["hourly_heatmap"]]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monthly-stats", response_model=List[MonthlyStats])
async def get_monthly_statistics(account_id: Optional[str] = None):
    """Get detailed monthly statistics"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return [MonthlyStats(**ms) for ms in metrics["monthly_stats"]]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Key metrics endpoints
@router.get("/metrics/sharpe")
async def get_sharpe_ratio(account_id: Optional[str] = None):
    """Get Sharpe Ratio"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return {"sharpe_ratio": metrics["sharpe_ratio"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/sortino")
async def get_sortino_ratio(account_id: Optional[str] = None):
    """Get Sortino Ratio and downside deviation"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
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
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return {"profit_factor": metrics["profit_factor"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/expectancy")
async def get_expectancy(account_id: Optional[str] = None):
    """Get Expectancy per trade"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return {"expectancy": metrics["expectancy"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/recovery-factor")
async def get_recovery_factor(account_id: Optional[str] = None):
    """Get Recovery Factor (Total Profit / Max Drawdown)"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return {"recovery_factor": metrics["recovery_factor"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/annual-return")
async def get_annual_return(account_id: Optional[str] = None):
    """Get Annual Return percentage"""
    try:
        metrics = MockAnalyticsEngine.get_mock_metrics()
        return {"annual_return": metrics["annual_return"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
