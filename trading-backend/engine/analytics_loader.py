"""
Analytics Data Loader - Database-backed metrics calculation

CORRECT ARCHITECTURE:
- Database is the single source of truth for historical data
- Broker (MT5) is for execution only, not analytics
- All metrics (Sharpe, Sortino, drawdown) calculated from complete trade history
"""

import logging
from datetime import datetime
from typing import List, Dict, Optional
from collections import defaultdict
import statistics

from .database import load_all_trades_from_db, load_daily_equity_history

logger = logging.getLogger(__name__)


class AnalyticsDataLoader:
    """Load and process trade data from database for analytics"""
    
    @staticmethod
    def load_all_trades() -> List[Dict]:
        """Load ALL historical trades from database
        
        Returns trades in chronological order (oldest → newest)
        """
        return load_all_trades_from_db()
    
    @staticmethod
    def load_equity_history() -> List[Dict]:
        """Load daily equity snapshots from database"""
        return load_daily_equity_history()
    
    @staticmethod
    def calculate_metrics_from_database(initial_balance: float = 10000.0) -> Dict:
        """Calculate real institutional metrics from complete database history
        
        This is the CORRECT way - never use broker.get_positions() for analytics.
        
        Returns dict with all metrics: win_rate, sharpe_ratio, sortino_ratio, etc.
        """
        try:
            # Load complete trade history from database
            trades = AnalyticsDataLoader.load_all_trades()
            equity_history = AnalyticsDataLoader.load_equity_history()
            
            if not trades:
                logger.warning("[ANALYTICS] No trades in database, returning default metrics")
                return AnalyticsDataLoader._get_default_metrics()
            
            logger.info(f"[ANALYTICS] Loading {len(trades)} trades from database")
            
            # Calculate metrics
            metrics = {
                "total_trades": len(trades),
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "avg_pnl": 0.0,
                "total_pnl": 0.0,
                "profit_factor": 0.0,
                "sharpe_ratio": 0.0,
                "sortino_ratio": 0.0,
                "max_drawdown": 0.0,
                "avg_rr": 0.0,
                "expectancy": 0.0,
                "consecutive_wins": 0,
                "consecutive_losses": 0,
                "recovery_factor": 0.0,
                "monthly_returns": [],
                "time_of_day_performance": [],
                "strategy_breakdown": []
            }
            
            # === CALCULATE WIN RATE ===
            winning_pnl = 0.0
            losing_pnl = 0.0
            pnl_list = []
            rr_list = []
            
            for trade in trades:
                pnl = trade.get('pnl', 0.0)
                pnl_list.append(pnl)
                
                if pnl > 0:
                    metrics["winning_trades"] += 1
                    winning_pnl += pnl
                elif pnl < 0:
                    metrics["losing_trades"] += 1
                    losing_pnl += abs(pnl)
                
                # Collect RR ratio if available
                if trade.get('rr_ratio'):
                    rr_list.append(trade.get('rr_ratio'))
            
            total_trades = metrics["total_trades"]
            if total_trades > 0:
                metrics["win_rate"] = round((metrics["winning_trades"] / total_trades) * 100, 2)
            
            # === CALCULATE PROFIT FACTOR ===
            if losing_pnl > 0:
                metrics["profit_factor"] = round(winning_pnl / losing_pnl, 2)
            else:
                metrics["profit_factor"] = winning_pnl if winning_pnl > 0 else 0
            
            # === CALCULATE TOTAL & AVG PNL ===
            metrics["total_pnl"] = round(sum(pnl_list), 2)
            if total_trades > 0:
                metrics["avg_pnl"] = round(metrics["total_pnl"] / total_trades, 2)
                metrics["expectancy"] = metrics["avg_pnl"]
            
            # === CALCULATE SHARPE RATIO ===
            if len(pnl_list) > 1:
                try:
                    mean_pnl = sum(pnl_list) / len(pnl_list)
                    std_dev = statistics.stdev(pnl_list)
                    if std_dev > 0:
                        # Assuming no risk-free rate for crypto/forex
                        metrics["sharpe_ratio"] = round(mean_pnl / std_dev, 2)
                except Exception as e:
                    logger.error(f"[ANALYTICS] Error calculating Sharpe ratio: {e}")
            
            # === CALCULATE SORTINO RATIO (downside deviation) ===
            if len(pnl_list) > 1:
                try:
                    mean_pnl = sum(pnl_list) / len(pnl_list)
                    downside_returns = [p - mean_pnl for p in pnl_list if p < mean_pnl]
                    if downside_returns:
                        downside_variance = sum(r ** 2 for r in downside_returns) / len(downside_returns)
                        downside_dev = downside_variance ** 0.5
                        if downside_dev > 0:
                            metrics["sortino_ratio"] = round(mean_pnl / downside_dev, 2)
                except Exception as e:
                    logger.error(f"[ANALYTICS] Error calculating Sortino ratio: {e}")
            
            # === CALCULATE AVERAGE RR ===
            if rr_list:
                metrics["avg_rr"] = round(sum(rr_list) / len(rr_list), 2)
            
            # === CALCULATE MAX DRAWDOWN (from equity history) ===
            if equity_history:
                try:
                    peak = equity_history[0].get('equity', initial_balance)
                    max_dd = 0.0
                    for point in equity_history:
                        equity = point.get('equity', initial_balance)
                        if equity > peak:
                            peak = equity
                        dd = ((peak - equity) / peak) * 100 if peak > 0 else 0
                        max_dd = max(max_dd, dd)
                    metrics["max_drawdown"] = round(max_dd, 2)
                except Exception as e:
                    logger.error(f"[ANALYTICS] Error calculating max drawdown: {e}")
            
            # === TIME OF DAY PERFORMANCE ===
            time_of_day = defaultdict(lambda: {"count": 0, "pnl": 0.0, "wins": 0})
            for trade in trades:
                hour = trade.get('entry_hour', 0)
                pnl = trade.get('pnl', 0.0)
                time_of_day[hour]["count"] += 1
                time_of_day[hour]["pnl"] += pnl
                if pnl > 0:
                    time_of_day[hour]["wins"] += 1
            
            for hour in range(24):
                if hour in time_of_day:
                    data = time_of_day[hour]
                    wr = (data["wins"] / data["count"] * 100) if data["count"] > 0 else 0
                    metrics["time_of_day_performance"].append({
                        "hour": hour,
                        "trades": data["count"],
                        "pnl": round(data["pnl"], 2),
                        "win_rate": round(wr, 2)
                    })
            
            # === MONTHLY RETURNS ===
            monthly_data = defaultdict(lambda: {"pnl": 0.0, "trades": 0})
            for trade in trades:
                exit_time_str = trade.get('exit_time', '')
                try:
                    exit_dt = datetime.fromisoformat(exit_time_str.replace('Z', '+00:00'))
                    month_key = exit_dt.strftime('%Y-%m')
                    monthly_data[month_key]["pnl"] += trade.get('pnl', 0.0)
                    monthly_data[month_key]["trades"] += 1
                except:
                    pass
            
            for month in sorted(monthly_data.keys()):
                metrics["monthly_returns"].append({
                    "month": month,
                    "pnl": round(monthly_data[month]["pnl"], 2),
                    "trades": monthly_data[month]["trades"]
                })
            
            # === STRATEGY BREAKDOWN ===
            strategy_data = defaultdict(lambda: {"count": 0, "pnl": 0.0, "wins": 0})
            for trade in trades:
                strategy = trade.get('strategy', 'CONFLUENT')
                pnl = trade.get('pnl', 0.0)
                strategy_data[strategy]["count"] += 1
                strategy_data[strategy]["pnl"] += pnl
                if pnl > 0:
                    strategy_data[strategy]["wins"] += 1
            
            for strategy, data in strategy_data.items():
                wr = (data["wins"] / data["count"] * 100) if data["count"] > 0 else 0
                avg_pnl = data["pnl"] / data["count"] if data["count"] > 0 else 0
                metrics["strategy_breakdown"].append({
                    "strategy": strategy,
                    "trades": data["count"],
                    "pnl": round(data["pnl"], 2),
                    "win_rate": round(wr, 2),
                    "avg_pnl": round(avg_pnl, 2)
                })
            
            # === CONSECUTIVE WINS/LOSSES ===
            max_consecutive_wins = 0
            max_consecutive_losses = 0
            current_wins = 0
            current_losses = 0
            
            for trade in trades:
                if trade.get('pnl', 0) > 0:
                    current_wins += 1
                    current_losses = 0
                    max_consecutive_wins = max(max_consecutive_wins, current_wins)
                else:
                    current_losses += 1
                    current_wins = 0
                    max_consecutive_losses = max(max_consecutive_losses, current_losses)
            
            metrics["consecutive_wins"] = max_consecutive_wins
            metrics["consecutive_losses"] = max_consecutive_losses
            
            # === RECOVERY FACTOR ===
            if metrics["max_drawdown"] > 0:
                metrics["recovery_factor"] = round(metrics["total_pnl"] / metrics["max_drawdown"], 2)
            
            logger.info(f"[ANALYTICS] Calculated metrics from {total_trades} trades: WR={metrics['win_rate']}%, PF={metrics['profit_factor']}, Sharpe={metrics['sharpe_ratio']}")
            
            return metrics
        
        except Exception as e:
            logger.error(f"[ANALYTICS] Error calculating metrics from database: {e}", exc_info=True)
            return AnalyticsDataLoader._get_default_metrics()
    
    @staticmethod
    def _get_default_metrics() -> Dict:
        """Default empty metrics when no trade data"""
        return {
            "total_trades": 0,
            "winning_trades": 0,
            "losing_trades": 0,
            "win_rate": 0.0,
            "avg_pnl": 0.0,
            "total_pnl": 0.0,
            "profit_factor": 0.0,
            "sharpe_ratio": 0.0,
            "sortino_ratio": 0.0,
            "max_drawdown": 0.0,
            "avg_rr": 0.0,
            "expectancy": 0.0,
            "consecutive_wins": 0,
            "consecutive_losses": 0,
            "recovery_factor": 0.0,
            "monthly_returns": [],
            "time_of_day_performance": [],
            "strategy_breakdown": []
        }
