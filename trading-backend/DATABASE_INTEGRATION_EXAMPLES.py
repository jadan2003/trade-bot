"""
Database Integration Examples
How to use the repository layer in API routes
"""

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from config.database import get_db
from config.repositories import (
    TradeRepository, SignalRepository, EquitySnapshotRepository,
    PerformanceMetricsRepository, SystemLogRepository, AccountRepository
)
from models.db_models import Trade, Signal, TradeType, TradeStatus
from datetime import datetime

# Example router
router = APIRouter()


# ============================================================================
# EXAMPLE 1: STORING A TRADE IN DATABASE
# ============================================================================

@router.post("/example/save-trade")
async def save_trade_to_db(db: Session = Depends(get_db)):
    """
    Example: Save a new trade to database
    This would be called after broker.place_order() succeeds
    """
    trade_repo = TradeRepository(db)
    
    # Create new trade record
    trade = trade_repo.create(
        account_id="demo_account",
        ticket="T-2847",
        symbol="EUR/USD",
        trade_type=TradeType.BUY,
        status=TradeStatus.FILLED,
        entry_price=1.0892,
        entry_time=datetime.utcnow(),
        entry_hour=datetime.utcnow().hour,
        stop_loss=1.0832,
        take_profit=1.0931,
        position_size=1.0,
        risk_reward_ratio=2.0,
        strategy="Breakout + Pullback",
        signal_confluence=91.0,
        notes="High confluence signal from H1 + M5"
    )
    
    return {
        "status": "saved",
        "trade_id": trade.id,
        "ticket": trade.ticket
    }


# ============================================================================
# EXAMPLE 2: RETRIEVING ACTIVE TRADES
# ============================================================================

@router.get("/example/active-trades")
async def get_active_trades_db(account_id: str, db: Session = Depends(get_db)):
    """
    Example: Get all active trades from database
    (instead of calling broker API each time)
    """
    trade_repo = TradeRepository(db)
    
    # Get from database (much faster than broker API)
    trades = trade_repo.get_active_trades(account_id)
    
    return {
        "count": len(trades),
        "trades": [
            {
                "ticket": t.ticket,
                "symbol": t.symbol,
                "type": t.trade_type.value,
                "entry_price": t.entry_price,
                "position_size": t.position_size,
                "pnl": t.pnl
            }
            for t in trades
        ]
    }


# ============================================================================
# EXAMPLE 3: STORING A SIGNAL IN DATABASE
# ============================================================================

@router.post("/example/save-signal")
async def save_signal_to_db(db: Session = Depends(get_db)):
    """
    Example: Save strategy signal to database
    This would be called after strategy.generate_signal()
    """
    signal_repo = SignalRepository(db)
    
    # Create signal record
    signal = signal_repo.create(
        account_id="demo_account",
        symbol="EUR/USD",
        signal_type=TradeType.BUY,
        total_score=91.0,
        trend_alignment_score=19.0,
        structure_break_score=18.0,
        volatility_condition_score=17.0,
        volume_spike_score=19.0,
        session_alignment_score=18.0,
        confidence=92.5,
        recommendation="STRONG BUY",
        h1_trend="UP",
        m5_signal="UP",
        market_regime="trending_up",
        entry_price=1.0892,
        stop_loss=1.0832,
        take_profit=1.0931,
        risk_reward_ratio=2.0,
        strategy_name="Multi-Timeframe Confluence"
    )
    
    return {
        "status": "saved",
        "signal_id": signal.id,
        "confluence_score": signal.total_score
    }


# ============================================================================
# EXAMPLE 4: EQUITY CURVE TRACKING
# ============================================================================

@router.post("/example/save-equity-snapshot")
async def save_equity_snapshot(db: Session = Depends(get_db)):
    """
    Example: Save equity snapshot for equity curve
    Called periodically (e.g., hourly) to track account equity
    """
    equity_repo = EquitySnapshotRepository(db)
    
    # Save snapshot (would get real values from broker)
    snapshot = equity_repo.create(
        account_id="demo_account",
        timestamp=datetime.utcnow(),
        balance=52847.32,
        equity=53219.87,
        daily_pnl=1247.55,
        cumulative_pnl=15432.19,
        peak_equity=53500.0,
        drawdown=1.2,
        max_drawdown=8.7,
        open_positions=3,
        margin_used=15000.0,
        margin_level=355.0
    )
    
    return {
        "status": "saved",
        "snapshot_id": snapshot.id,
        "equity": snapshot.equity
    }


# ============================================================================
# EXAMPLE 5: QUERYING EQUITY CURVE
# ============================================================================

@router.get("/example/equity-curve")
async def get_equity_curve(account_id: str, days: int = 30, db: Session = Depends(get_db)):
    """
    Example: Get equity curve from database for charting
    Much faster than recalculating from individual trades
    """
    equity_repo = EquitySnapshotRepository(db)
    
    snapshots = equity_repo.get_equity_curve(account_id, days)
    
    return {
        "count": len(snapshots),
        "equity_curve": [
            {
                "timestamp": s.timestamp.isoformat(),
                "equity": s.equity,
                "drawdown": s.drawdown
            }
            for s in snapshots
        ]
    }


# ============================================================================
# EXAMPLE 6: PERFORMANCE METRICS
# ============================================================================

@router.get("/example/performance-metrics")
async def get_performance_metrics(account_id: str, db: Session = Depends(get_db)):
    """
    Example: Get monthly performance metrics from database
    """
    metrics_repo = PerformanceMetricsRepository(db)
    
    monthly = metrics_repo.get_monthly_metrics(account_id, months=6)
    
    return {
        "count": len(monthly),
        "metrics": [
            {
                "date": m.date.isoformat(),
                "total_trades": m.total_trades,
                "win_rate": m.win_rate,
                "profit_factor": m.profit_factor,
                "sharpe_ratio": m.sharpe_ratio,
                "period_return": m.period_return
            }
            for m in monthly
        ]
    }


# ============================================================================
# EXAMPLE 7: TRADE ANALYSIS
# ============================================================================

@router.get("/example/trade-analysis")
async def trade_analysis(account_id: str, symbol: str, db: Session = Depends(get_db)):
    """
    Example: Analyze trades for specific symbol
    """
    trade_repo = TradeRepository(db)
    
    trades = trade_repo.get_trades_by_symbol(symbol, account_id, limit=50)
    
    if not trades:
        return {"message": "No trades found"}
    
    # Calculate stats
    winning = len([t for t in trades if t.pnl > 0])
    total_pnl = sum(t.pnl for t in trades)
    avg_rr = sum(t.risk_reward_ratio for t in trades) / len(trades)
    
    return {
        "symbol": symbol,
        "total_trades": len(trades),
        "winning_trades": winning,
        "win_rate": (winning / len(trades) * 100) if trades else 0,
        "total_pnl": total_pnl,
        "avg_rr": avg_rr,
        "trades": [
            {
                "ticket": t.ticket,
                "entry_time": t.entry_time.isoformat(),
                "entry_price": t.entry_price,
                "pnl": t.pnl,
                "strategy": t.strategy
            }
            for t in trades[:5]  # Last 5 trades
        ]
    }


# ============================================================================
# EXAMPLE 8: CLOSING TRADE & RECORDING RESULT
# ============================================================================

@router.post("/example/close-trade-with-log")
async def close_trade_and_log(ticket: str, exit_price: float, db: Session = Depends(get_db)):
    """
    Example: Close trade and record result in database
    """
    trade_repo = TradeRepository(db)
    log_repo = SystemLogRepository(db)
    
    # Get trade
    trade = trade_repo.get_by_ticket(ticket)
    if not trade:
        raise HTTPException(status_code=404, detail="Trade not found")
    
    # Calculate P&L
    if trade.trade_type == TradeType.BUY:
        pnl = (exit_price - trade.entry_price) * trade.position_size * 100000
    else:
        pnl = (trade.entry_price - exit_price) * trade.position_size * 100000
    
    # Update trade
    trade_repo.update(
        trade.id,
        exit_price=exit_price,
        exit_time=datetime.utcnow(),
        pnl=pnl,
        pnl_percent=(pnl / (trade.entry_price * trade.position_size * 100000)) * 100,
        status=TradeStatus.CLOSED
    )
    
    # Log the event
    log_repo.create(
        account_id=trade.account_id,
        log_level="INFO",
        component="TradingEngine",
        message=f"Trade {ticket} closed with P&L: ${pnl:.2f}",
        trade_ticket=ticket
    )
    
    return {
        "status": "closed",
        "ticket": ticket,
        "pnl": pnl,
        "pnl_percent": (pnl / (trade.entry_price * trade.position_size * 100000)) * 100
    }


# ============================================================================
# EXAMPLE 9: STRATEGY PARAMETER UPDATES
# ============================================================================

@router.put("/example/update-strategy-params")
async def update_strategy_params(
    strategy_name: str,
    min_confluence: float,
    account_id: str = "demo_account",
    db: Session = Depends(get_db)
):
    """
    Example: Update strategy parameters
    """
    params_repo = StrategyParameterRepository(db)
    from config.repositories import StrategyParameterRepository
    
    # Get existing or create new
    params = params_repo.get_by_name(account_id, strategy_name)
    
    if params:
        params_repo.update(
            params.id,
            min_confluence_threshold=min_confluence
        )
    else:
        params = params_repo.create(
            account_id=account_id,
            strategy_name=strategy_name,
            min_confluence_threshold=min_confluence
        )
    
    return {
        "status": "updated",
        "strategy": strategy_name,
        "min_confluence": min_confluence
    }


# ============================================================================
# EXAMPLE 10: SYSTEM LOGGING
# ============================================================================

@router.post("/example/log-event")
async def log_event(
    account_id: str,
    message: str,
    log_level: str = "INFO",
    db: Session = Depends(get_db)
):
    """
    Example: Log system event
    """
    log_repo = SystemLogRepository(db)
    
    log_entry = log_repo.create(
        account_id=account_id,
        log_level=log_level,
        component="API",
        message=message
    )
    
    return {
        "status": "logged",
        "log_id": log_entry.id
    }


# ============================================================================
# INTEGRATION WITH EXISTING ROUTES
# ============================================================================

"""
To integrate database storage in existing routes:

1. In trading.py:
   - After broker.place_order(), call trade_repo.create() to store trade
   - After broker.close_position(), call trade_repo.update() with results

2. In strategies.py:
   - After strategy.generate_signal(), call signal_repo.create() to store

3. In portfolio.py:
   - Call equity_repo.create() after each equity update
   - Query equity_repo.get_equity_curve() for charts

4. In analytics.py:
   - Query trade_repo.get_account_trades() to calculate metrics
   - Store metrics in metrics_repo for fast retrieval

5. Everywhere:
   - Use log_repo.create() for audit trail
   - Handle database errors gracefully
"""
