"""
Advanced Analytics Engine
Computes institutional-grade metrics: Sharpe, Sortino, Profit Factor, Time-of-Day Performance
"""
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
import math
from collections import defaultdict


@dataclass
class TradeRecord:
    """Individual trade record"""
    id: str
    entry_price: float
    exit_price: float
    entry_time: datetime
    exit_time: datetime
    pnl: float
    quantity: float
    strategy: str
    rr_ratio: float
    is_winning: bool
    entry_hour: int = field(init=False)
    
    def __post_init__(self):
        self.entry_hour = self.entry_time.hour


@dataclass
class AnalyticsMetrics:
    """Complete analytics data structure"""
    win_rate: float
    avg_rr: float
    expectancy: float
    sharpe_ratio: float
    sortino_ratio: float
    profit_factor: float
    max_drawdown: float
    consecutive_losses: int
    time_of_day_performance: Dict[int, Dict]  # hour -> {trades, pnl, win_rate}
    strategy_breakdown: List[Dict]  # [{name, trades, pnl, win_rate, avg_rr}]
    equity_curve: List[Dict]  # [{date, equity}]
    monthly_returns: List[Dict]  # [{month, return_pct}]
    hourly_heatmap: List[Dict]  # [{hour, day, trades, pnl}]
    monthly_stats: List[Dict]  # [{month, trades, pnl, win_rate}]
    consecutive_win_streak: int
    recovery_factor: float
    sortino_downside_deviation: float
    annual_return: float


class AnalyticsEngine:
    """Computes institutional-grade trading metrics"""
    
    def __init__(self, initial_balance: float, risk_free_rate: float = 0.02, trading_days_per_year: int = 252):
        self.initial_balance = initial_balance
        self.risk_free_rate = risk_free_rate  # Annual risk-free rate for Sharpe calculation
        self.trading_days_per_year = trading_days_per_year
        self.trades: List[TradeRecord] = []
        self.daily_pnl_history: List[float] = []
        self.equity_history: List[Tuple[datetime, float]] = []
        
    def add_trade(self, trade_id: str, entry_price: float, exit_price: float, 
                  entry_time: datetime, exit_time: datetime, pnl: float, 
                  quantity: float, strategy: str, rr_ratio: float):
        """Record a completed trade"""
        is_winning = pnl >= 0
        trade = TradeRecord(
            id=trade_id,
            entry_price=entry_price,
            exit_price=exit_price,
            entry_time=entry_time,
            exit_time=exit_time,
            pnl=pnl,
            quantity=quantity,
            strategy=strategy,
            rr_ratio=rr_ratio,
            is_winning=is_winning
        )
        self.trades.append(trade)
    
    def record_daily_pnl(self, daily_pnl: float, date: datetime, current_equity: float):
        """Record daily P&L and equity"""
        self.daily_pnl_history.append(daily_pnl)
        self.equity_history.append((date, current_equity))
    
    def calculate_win_rate(self) -> float:
        """Win rate: (winning trades / total trades) * 100"""
        if not self.trades:
            return 0.0
        winning = sum(1 for t in self.trades if t.is_winning)
        return (winning / len(self.trades)) * 100
    
    def calculate_avg_rr(self) -> float:
        """Average Risk-Reward ratio across all trades"""
        if not self.trades:
            return 0.0
        return sum(t.rr_ratio for t in self.trades) / len(self.trades)
    
    def calculate_expectancy(self) -> float:
        """Expected profit per trade"""
        if not self.trades:
            return 0.0
        total_pnl = sum(t.pnl for t in self.trades)
        return total_pnl / len(self.trades)
    
    def calculate_profit_factor(self) -> float:
        """Profit Factor: Gross Profit / Gross Loss"""
        gross_profit = sum(t.pnl for t in self.trades if t.is_winning)
        gross_loss = abs(sum(t.pnl for t in self.trades if not t.is_winning))
        
        if gross_loss <= 0:
            return 0.0 if gross_profit == 0 else float('inf')
        return gross_profit / gross_loss
    
    def calculate_sharpe_ratio(self) -> float:
        """Sharpe Ratio: (Mean Return - Risk-Free Rate) / Std Dev of Returns"""
        if len(self.daily_pnl_history) < 2:
            return 0.0
        
        returns = [pnl / self.initial_balance for pnl in self.daily_pnl_history]
        mean_return = sum(returns) / len(returns)
        
        # Annualize
        annual_return = mean_return * self.trading_days_per_year
        
        # Standard deviation
        variance = sum((r - mean_return) ** 2 for r in returns) / len(returns)
        daily_std = math.sqrt(variance)
        annual_std = daily_std * math.sqrt(self.trading_days_per_year)
        
        if annual_std == 0:
            return 0.0
        
        sharpe = (annual_return - self.risk_free_rate) / annual_std
        return sharpe
    
    def calculate_sortino_ratio(self) -> Tuple[float, float]:
        """Sortino Ratio: (Mean Return - Risk-Free Rate) / Downside Deviation
        Returns: (sortino_ratio, downside_deviation)
        """
        if len(self.daily_pnl_history) < 2:
            return 0.0, 0.0
        
        returns = [pnl / self.initial_balance for pnl in self.daily_pnl_history]
        mean_return = sum(returns) / len(returns)
        
        # Annualize
        annual_return = mean_return * self.trading_days_per_year
        
        # Downside deviation (only negative returns)
        downside_returns = [r for r in returns if r < 0]
        if downside_returns:
            downside_variance = sum(r ** 2 for r in downside_returns) / len(returns)
            daily_downside_std = math.sqrt(downside_variance)
        else:
            daily_downside_std = 0.0
        
        annual_downside_std = daily_downside_std * math.sqrt(self.trading_days_per_year)
        
        if annual_downside_std == 0:
            sortino = 0.0
        else:
            sortino = (annual_return - self.risk_free_rate) / annual_downside_std
        
        return sortino, annual_downside_std
    
    def calculate_max_drawdown(self) -> float:
        """Maximum Drawdown: (Peak - Trough) / Peak"""
        if not self.equity_history:
            return 0.0
        
        max_drawdown = 0.0
        peak_equity = self.equity_history[0][1]
        
        for _, equity in self.equity_history:
            if equity > peak_equity:
                peak_equity = equity
            drawdown = (peak_equity - equity) / peak_equity if peak_equity > 0 else 0
            if drawdown > max_drawdown:
                max_drawdown = drawdown
        
        return max_drawdown * 100
    
    def calculate_consecutive_losses(self) -> int:
        """Maximum consecutive losing trades"""
        if not self.trades:
            return 0
        
        max_consecutive = 0
        current_consecutive = 0
        
        for trade in self.trades:
            if not trade.is_winning:
                current_consecutive += 1
                max_consecutive = max(max_consecutive, current_consecutive)
            else:
                current_consecutive = 0
        
        return max_consecutive
    
    def calculate_consecutive_wins(self) -> int:
        """Current or max consecutive winning trades"""
        if not self.trades:
            return 0
        
        current_consecutive = 0
        for trade in reversed(self.trades):
            if trade.is_winning:
                current_consecutive += 1
            else:
                break
        
        return current_consecutive
    
    def calculate_recovery_factor(self) -> float:
        """Recovery Factor: Total Profit / Max Drawdown (in dollars)"""
        total_pnl = sum(t.pnl for t in self.trades)
        max_drawdown_dollars = (self.calculate_max_drawdown() / 100) * self.initial_balance
        
        if max_drawdown_dollars == 0:
            return 0.0
        
        return total_pnl / max_drawdown_dollars
    
    def calculate_annual_return(self) -> float:
        """Annual percentage return"""
        if not self.equity_history:
            return 0.0
        
        initial_equity = self.equity_history[0][1]
        final_equity = self.equity_history[-1][1]
        
        # Estimate trading days
        first_date = self.equity_history[0][0]
        last_date = self.equity_history[-1][0]
        days_traded = (last_date - first_date).days
        years = days_traded / 365.0 if days_traded > 0 else 1.0
        
        if initial_equity == 0:
            return 0.0
        
        total_return = (final_equity - initial_equity) / initial_equity
        annual_return = total_return / years if years > 0 else total_return
        
        return annual_return * 100
    
    def calculate_time_of_day_performance(self) -> Dict[int, Dict]:
        """Performance broken down by hour of entry"""
        hourly_stats = defaultdict(lambda: {"trades": 0, "pnl": 0.0, "winning": 0, "losing": 0})
        
        for trade in self.trades:
            hour = trade.entry_hour
            hourly_stats[hour]["trades"] += 1
            hourly_stats[hour]["pnl"] += trade.pnl
            if trade.is_winning:
                hourly_stats[hour]["winning"] += 1
            else:
                hourly_stats[hour]["losing"] += 1
        
        # Calculate win rates
        for hour in hourly_stats:
            total = hourly_stats[hour]["trades"]
            if total > 0:
                hourly_stats[hour]["win_rate"] = (hourly_stats[hour]["winning"] / total) * 100
            else:
                hourly_stats[hour]["win_rate"] = 0.0
        
        return dict(hourly_stats)
    
    def calculate_strategy_breakdown(self) -> List[Dict]:
        """Performance by strategy"""
        strategy_stats = defaultdict(lambda: {
            "trades": 0, 
            "pnl": 0.0, 
            "winning": 0, 
            "losing": 0,
            "rr_sum": 0.0
        })
        
        for trade in self.trades:
            strategy = trade.strategy
            strategy_stats[strategy]["trades"] += 1
            strategy_stats[strategy]["pnl"] += trade.pnl
            strategy_stats[strategy]["rr_sum"] += trade.rr_ratio
            if trade.is_winning:
                strategy_stats[strategy]["winning"] += 1
            else:
                strategy_stats[strategy]["losing"] += 1
        
        # Convert to list and calculate metrics
        result = []
        for strategy_name, stats in strategy_stats.items():
            total = stats["trades"]
            result.append({
                "name": strategy_name,
                "trades": total,
                "pnl": round(stats["pnl"], 2),
                "win_rate": (stats["winning"] / total * 100) if total > 0 else 0.0,
                "avg_rr": round(stats["rr_sum"] / total, 2) if total > 0 else 0.0
            })
        
        # Sort by PnL descending
        result.sort(key=lambda x: x["pnl"], reverse=True)
        return result
    
    def calculate_monthly_returns(self) -> List[Dict]:
        """Monthly return percentages"""
        if not self.daily_pnl_history or not self.equity_history:
            return []
        
        monthly_data = defaultdict(lambda: {"equity_start": 0, "equity_end": 0, "pnl": 0})
        
        for date, equity in self.equity_history:
            month_key = date.strftime("%b")  # Jan, Feb, etc.
            if month_key not in monthly_data:
                monthly_data[month_key]["equity_start"] = equity
            monthly_data[month_key]["equity_end"] = equity
        
        result = []
        for month in sorted(monthly_data.keys(), key=lambda m: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", 
                                                                  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].index(m) 
                           if m in ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"] else 999):
            start = monthly_data[month]["equity_start"]
            end = monthly_data[month]["equity_end"]
            if start > 0:
                return_pct = ((end - start) / start) * 100
            else:
                return_pct = 0.0
            
            result.append({
                "month": month,
                "return": round(return_pct, 2)
            })
        
        return result
    
    def calculate_hourly_heatmap(self) -> List[Dict]:
        """Trade performance by hour and day of week"""
        heatmap_data = defaultdict(lambda: {"trades": 0, "pnl": 0.0})
        
        for trade in self.trades:
            day_name = trade.entry_time.strftime("%a")  # Mon, Tue, etc.
            hour = trade.entry_hour
            key = (day_name, hour)
            heatmap_data[key]["trades"] += 1
            heatmap_data[key]["pnl"] += trade.pnl
        
        result = []
        for (day, hour), stats in heatmap_data.items():
            result.append({
                "day": day,
                "hour": hour,
                "trades": stats["trades"],
                "pnl": round(stats["pnl"], 2)
            })
        
        return result
    
    def calculate_equity_curve(self) -> List[Dict]:
        """Equity curve over time"""
        result = []
        for date, equity in self.equity_history:
            result.append({
                "date": date.strftime("%b %d"),
                "equity": round(equity, 2)
            })
        
        return result
    
    def calculate_monthly_stats(self) -> List[Dict]:
        """Monthly statistics"""
        monthly_trades = defaultdict(lambda: {"trades": [], "pnl": 0.0, "winning": 0})
        
        for trade in self.trades:
            month_key = trade.entry_time.strftime("%b")
            monthly_trades[month_key]["trades"].append(trade)
            monthly_trades[month_key]["pnl"] += trade.pnl
            if trade.is_winning:
                monthly_trades[month_key]["winning"] += 1
        
        result = []
        for month in sorted(monthly_trades.keys(), key=lambda m: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", 
                                                                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].index(m) 
                           if m in ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"] else 999):
            data = monthly_trades[month]
            total_trades = len(data["trades"])
            result.append({
                "month": month,
                "trades": total_trades,
                "pnl": round(data["pnl"], 2),
                "win_rate": (data["winning"] / total_trades * 100) if total_trades > 0 else 0.0
            })
        
        return result
    
    def compute_all_metrics(self) -> AnalyticsMetrics:
        """Compute all analytics metrics"""
        sortino, downside_deviation = self.calculate_sortino_ratio()
        
        return AnalyticsMetrics(
            win_rate=round(self.calculate_win_rate(), 2),
            avg_rr=round(self.calculate_avg_rr(), 2),
            expectancy=round(self.calculate_expectancy(), 2),
            sharpe_ratio=round(self.calculate_sharpe_ratio(), 2),
            sortino_ratio=round(sortino, 2),
            profit_factor=round(self.calculate_profit_factor(), 2),
            max_drawdown=round(self.calculate_max_drawdown(), 2),
            consecutive_losses=self.calculate_consecutive_losses(),
            consecutive_win_streak=self.calculate_consecutive_wins(),
            recovery_factor=round(self.calculate_recovery_factor(), 2),
            sortino_downside_deviation=round(downside_deviation, 4),
            annual_return=round(self.calculate_annual_return(), 2),
            time_of_day_performance=self.calculate_time_of_day_performance(),
            strategy_breakdown=self.calculate_strategy_breakdown(),
            equity_curve=self.calculate_equity_curve(),
            monthly_returns=self.calculate_monthly_returns(),
            hourly_heatmap=self.calculate_hourly_heatmap(),
            monthly_stats=self.calculate_monthly_stats()
        )
