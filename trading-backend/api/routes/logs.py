"""
Logs & Statistics API Routes
Trade execution logs, errors, and latency statistics
"""
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from datetime import datetime
from typing import List, Literal, Optional
from collections import defaultdict
import statistics
import logging
import json
from io import StringIO
import csv
import os
from engine.broker_mt5 import MT5Broker

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Logs"])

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

# ============================================================================
# Data Models
# ============================================================================

class TradeLog(BaseModel):
    """Trade execution log"""
    id: str
    timestamp: str
    symbol: str
    side: Literal['BUY', 'SELL']
    entryPrice: float
    exitPrice: float | None = None
    spreadAtEntry: float
    latency: int  # ms
    status: Literal['executed', 'rejected', 'partial']
    reason: str | None = None
    pnl: float | None = None


class ErrorLog(BaseModel):
    """Error log entry"""
    id: str
    timestamp: str
    level: Literal['WARNING', 'ERROR', 'CRITICAL']
    component: str
    message: str
    details: str | None = None


class LatencyStats(BaseModel):
    """Latency statistics"""
    avg: float
    min: float
    max: float
    p95: float
    p99: float


# ============================================================================
# In-Memory Log Storage
# ============================================================================

_trade_logs: List[TradeLog] = []
_error_logs: List[ErrorLog] = []
_latency_samples: List[int] = []

# Max logs to store
MAX_TRADE_LOGS = 1000
MAX_ERROR_LOGS = 500


# ============================================================================
# Trade Execution Log Endpoints
# ============================================================================

@router.get("/trades", response_model=List[TradeLog])
async def get_trade_logs(
    limit: int = Query(100, ge=1, le=1000),
    status: Literal['all', 'executed', 'rejected', 'partial'] = 'all',
    symbol: str | None = None
):
    """
    Get trade execution logs from real MT5 account
    
    Parameters:
    - limit: Number of logs to return
    - status: Filter by execution status
    - symbol: Filter by trading symbol
    """
    try:
        broker = get_broker()
        if not broker or not broker.connected:
            # Fall back to in-memory logs if broker not available
            logs = _trade_logs
        else:
            # Get real trades from MT5
            mt5_trades = broker.get_trades()
            logs = []
            for trade in mt5_trades:
                log = TradeLog(
                    id=trade.get("id", ""),
                    timestamp=trade.get("open_time", datetime.now().isoformat()),
                    symbol=trade.get("symbol", ""),
                    side=trade.get("type", "BUY"),
                    entryPrice=float(trade.get("entry_price", 0)),
                    exitPrice=float(trade.get("exit_price", 0)) if trade.get("exit_price") else None,
                    spreadAtEntry=0.0,
                    latency=0,
                    status="executed" if trade.get("status") == "closed" else "executed",
                    pnl=float(trade.get("pnl", 0))
                )
                logs.append(log)
        
        # Apply filters
        if status != 'all':
            logs = [l for l in logs if l.status == status]
        
        if symbol:
            logs = [l for l in logs if l.symbol == symbol]
        
        # Return most recent N
        return logs[-limit:]
    except Exception as e:
        logger.error(f"❌ Error getting trade logs: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.post("/trades/add")
async def add_trade_log(log: TradeLog):
    """
    Add a new trade execution log
    
    Called by trading engine after each trade
    """
    try:
        _trade_logs.append(log)
        
        # Keep memory bounded
        if len(_trade_logs) > MAX_TRADE_LOGS:
            _trade_logs.pop(0)
        
        # Record latency
        _latency_samples.append(log.latency)
        if len(_latency_samples) > 10000:
            _latency_samples.pop(0)
        
        logger.debug(f"📊 Trade log recorded: {log.symbol} {log.side} @ {log.latency}ms")
        
        return {"status": "success", "message": "Log recorded"}
    except Exception as e:
        logger.error(f"❌ Error adding trade log: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Error Log Endpoints
# ============================================================================

@router.get("/errors", response_model=List[ErrorLog])
async def get_error_logs(
    limit: int = Query(50, ge=1, le=500),
    level: Literal['all', 'WARNING', 'ERROR', 'CRITICAL'] = 'all',
    component: str | None = None
):
    """
    Get error logs
    
    Parameters:
    - limit: Number of logs to return
    - level: Filter by severity level
    - component: Filter by component
    """
    try:
        logs = _error_logs
        
        # Apply filters
        if level != 'all':
            logs = [l for l in logs if l.level == level]
        
        if component:
            logs = [l for l in logs if l.component == component]
        
        # Return most recent N
        return logs[-limit:]
    except Exception as e:
        logger.error(f"❌ Error getting error logs: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.post("/errors/add")
async def add_error_log(log: ErrorLog):
    """
    Add an error log entry
    
    Called by error handlers throughout the system
    """
    try:
        _error_logs.append(log)
        
        # Keep memory bounded
        if len(_error_logs) > MAX_ERROR_LOGS:
            _error_logs.pop(0)
        
        emoji = "🔴" if log.level == "CRITICAL" else "❌" if log.level == "ERROR" else "⚠️"
        logger.log(
            level=logging.CRITICAL if log.level == "CRITICAL" else logging.ERROR if log.level == "ERROR" else logging.WARNING,
            msg=f"{emoji} [{log.component}] {log.message}"
        )
        
        return {"status": "success", "message": "Error logged"}
    except Exception as e:
        logger.error(f"❌ Error adding error log: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Statistics Endpoints
# ============================================================================

@router.get("/latency-stats", response_model=LatencyStats)
async def get_latency_stats():
    """
    Get latency statistics
    
    Returns min, max, average, p95, p99 latencies
    """
    try:
        if not _latency_samples:
            return LatencyStats(avg=0, min=0, max=0, p95=0, p99=0)
        
        sorted_samples = sorted(_latency_samples)
        
        p95_idx = int(len(sorted_samples) * 0.95)
        p99_idx = int(len(sorted_samples) * 0.99)
        
        stats = LatencyStats(
            avg=statistics.mean(_latency_samples),
            min=min(_latency_samples),
            max=max(_latency_samples),
            p95=sorted_samples[p95_idx] if p95_idx < len(sorted_samples) else 0,
            p99=sorted_samples[p99_idx] if p99_idx < len(sorted_samples) else 0,
        )
        
        return stats
    except Exception as e:
        logger.error(f"❌ Error calculating latency stats: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/execution-stats")
async def get_execution_stats():
    """
    Get trade execution statistics
    
    Returns execution rate, rejection rate, by symbol breakdown
    """
    try:
        if not _trade_logs:
            return {
                "total": 0,
                "executed": 0,
                "rejected": 0,
                "partial": 0,
                "execution_rate": 0,
                "avg_spread": 0,
                "by_symbol": {}
            }
        
        executed = len([l for l in _trade_logs if l.status == 'executed'])
        rejected = len([l for l in _trade_logs if l.status == 'rejected'])
        partial = len([l for l in _trade_logs if l.status == 'partial'])
        
        execution_rate = (executed / len(_trade_logs)) * 100 if _trade_logs else 0
        
        avg_spread = statistics.mean([l.spreadAtEntry for l in _trade_logs]) if _trade_logs else 0
        
        # By symbol breakdown
        by_symbol = defaultdict(lambda: {"count": 0, "executed": 0, "rejected": 0})
        for log in _trade_logs:
            by_symbol[log.symbol]["count"] += 1
            if log.status == 'executed':
                by_symbol[log.symbol]["executed"] += 1
            elif log.status == 'rejected':
                by_symbol[log.symbol]["rejected"] += 1
        
        return {
            "total": len(_trade_logs),
            "executed": executed,
            "rejected": rejected,
            "partial": partial,
            "execution_rate": round(execution_rate, 2),
            "avg_spread": round(avg_spread, 2),
            "by_symbol": dict(by_symbol)
        }
    except Exception as e:
        logger.error(f"❌ Error getting execution stats: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/profitability-stats")
async def get_profitability_stats():
    """
    Get profitability statistics from closed trades
    """
    try:
        closed_trades = [l for l in _trade_logs if l.pnl is not None]
        
        if not closed_trades:
            return {
                "total_pnl": 0,
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0,
                "avg_win": 0,
                "avg_loss": 0,
                "profit_factor": 0
            }
        
        total_pnl = sum([l.pnl for l in closed_trades])
        winning = [l for l in closed_trades if l.pnl > 0]
        losing = [l for l in closed_trades if l.pnl < 0]
        
        win_rate = (len(winning) / len(closed_trades)) * 100 if closed_trades else 0
        
        avg_win = statistics.mean([l.pnl for l in winning]) if winning else 0
        avg_loss = statistics.mean([abs(l.pnl) for l in losing]) if losing else 0
        
        total_wins = sum([l.pnl for l in winning]) if winning else 0
        total_losses = abs(sum([l.pnl for l in losing])) if losing else 0
        
        profit_factor = total_wins / total_losses if total_losses > 0 else 0
        
        return {
            "total_pnl": round(total_pnl, 2),
            "total_trades": len(closed_trades),
            "winning_trades": len(winning),
            "losing_trades": len(losing),
            "win_rate": round(win_rate, 2),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "profit_factor": round(profit_factor, 2)
        }
    except Exception as e:
        logger.error(f"❌ Error getting profitability stats: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


# ============================================================================
# Log Management Endpoints
# ============================================================================

@router.post("/clear")
async def clear_logs():
    """
    Clear all logs
    
    WARNING: This cannot be undone
    """
    try:
        global _trade_logs, _error_logs, _latency_samples
        
        trade_count = len(_trade_logs)
        error_count = len(_error_logs)
        
        _trade_logs.clear()
        _error_logs.clear()
        _latency_samples.clear()
        
        logger.warning(f"🗑️ Logs cleared: {trade_count} trades, {error_count} errors")
        
        return {
            "status": "success",
            "message": f"Cleared {trade_count} trade logs and {error_count} error logs"
        }
    except Exception as e:
        logger.error(f"❌ Error clearing logs: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/export")
async def export_logs():
    """
    Export all logs as CSV
    
    Returns downloadable CSV file with all trade and error logs
    """
    try:
        output = StringIO()
        writer = csv.writer(output)
        
        # Write trade logs
        writer.writerow(['TYPE', 'TIMESTAMP', 'SYMBOL', 'SIDE', 'ENTRY_PRICE', 'EXIT_PRICE', 
                        'SPREAD_PIPS', 'LATENCY_MS', 'STATUS', 'PNL', 'REASON'])
        
        for log in _trade_logs:
            writer.writerow([
                'TRADE', log.timestamp, log.symbol, log.side, log.entryPrice,
                log.exitPrice or '', log.spreadAtEntry, log.latency, log.status,
                log.pnl or '', log.reason or ''
            ])
        
        # Write error logs
        for log in _error_logs:
            writer.writerow([
                'ERROR', log.timestamp, log.component, log.level, log.message,
                '', '', '', '', '', log.details or ''
            ])
        
        csv_content = output.getvalue()
        
        logger.info(f"📥 Logs exported: {len(_trade_logs)} trades, {len(_error_logs)} errors")
        
        return StreamingResponse(
            iter([csv_content]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=trading-logs.csv"}
        )
    except Exception as e:
        logger.error(f"❌ Error exporting logs: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))


@router.get("/summary")
async def get_logs_summary():
    """
    Get summary of all logs
    
    Returns counts and key statistics
    """
    try:
        trade_stats = await get_execution_stats()
        profit_stats = await get_profitability_stats()
        latency_stats = await get_latency_stats()
        
        critical_errors = len([e for e in _error_logs if e.level == 'CRITICAL'])
        error_count = len([e for e in _error_logs if e.level == 'ERROR'])
        warnings = len([e for e in _error_logs if e.level == 'WARNING'])
        
        return {
            "trade_execution": trade_stats,
            "profitability": profit_stats,
            "latency": latency_stats.dict(),
            "errors": {
                "critical": critical_errors,
                "errors": error_count,
                "warnings": warnings,
                "total": len(_error_logs)
            },
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"❌ Error getting logs summary: {str(e)}", exc_info=True)
        raise HTTPException(500, str(e))
