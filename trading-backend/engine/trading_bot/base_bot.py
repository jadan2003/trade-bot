"""
Trading Bot - Main orchestrator for automated trading system
Integrates signal generation, risk management, and trade execution
"""

import asyncio
import logging
from typing import Optional
from dataclasses import dataclass, field
from datetime import datetime

import MetaTrader5 as mt5

from ..database import get_database

logger = logging.getLogger(__name__)


@dataclass
class BotConfig:
    """Trading bot configuration"""
    is_active: bool = False
    risk_per_trade: float = 1.0  # % of balance per trade (1.0% for proper lot sizing on KES account)
    max_trades_per_day: int = 3  # Max trades per day (separate from concurrent limit)
    max_daily_loss: float = 3.0  # % of balance
    max_drawdown: float = 5.0  # % of equity
    confluence_threshold: int = 30  # Signal confidence threshold (0-100)
    trading_pairs: list = field(default_factory=lambda: ['EURUSDm', 'GBPUSDm', 'USDJPYm'])
    allow_london: bool = True
    allow_ny: bool = True
    demo_mode: bool = False  # Bypass session filter for testing (False = respect London/NY hours, True = test anytime)
    api_key: str = ""
    api_secret: str = ""
    min_cycles_between_closes: int = 1  # Min cycles before re-entering same pair after close


@dataclass
class BotState:
    """Trading bot runtime state"""
    is_running: bool = False
    trades_today: int = 0
    daily_pnl: float = 0.0
    active_trades: int = 0
    consecutive_losses: int = 0
    last_signal: Optional[str] = None
    last_signal_time: Optional[datetime] = None
    session: str = "CLOSED"
    next_session_start: Optional[datetime] = None
    recent_signals: dict = field(default_factory=dict)  # Track latest signal per pair (dict not list)
    
    # Daily tracking fields (persistent across closed trades)
    session_start_balance: float = 0.0
    session_start_time: Optional[datetime] = None
    session_closed_pnl: float = 0.0  # Sum of all closed trades today
    max_equity_today: float = 0.0  # For drawdown calculation
    
    # Session tracking for database
    session_id: int = -1  # Database session ID
    total_trades_all_time: int = 0  # Total trades from database


class TradingBot:
    """Professional trading bot with integrated risk and execution"""
    
    CYCLE_INTERVAL = 5  # seconds between analysis cycles
    
    def __init__(self, config: BotConfig, broker):
        """Initialize bot with configuration and broker"""
        self.config = config
        self.broker = broker
        self.state = BotState()
        self._recently_closed_pairs = {}  # Track {pair: cycle_closed_at}
        
        # Import and initialize sub-engines
        try:
            from .signal_engine import SignalEngine
            from .risk_manager import RiskManager
            from .execution_engine import ExecutionEngine
            from .session_filter import SessionFilter
            
            self.signal_engine = SignalEngine()
            self.risk_manager = RiskManager(broker)
            self.execution_engine = ExecutionEngine(broker)
            self.session_filter = SessionFilter()
        except ImportError as e:
            logger.error(f"Error importing engines: {e}")
        
        # Load historical trades from database
        try:
            db = get_database()
            all_historical_trades = db.get_all_trades()
            
            # Store ALL trades separately for analytics (read from this, not closed_trades dict)
            self.all_historical_trades = all_historical_trades
            logger.info(f"[INIT] Loaded {len(all_historical_trades)} historical trades from database for analytics")
            
            # Populate execution_engine.closed_trades with only recent 50 (for immediate memory reference)
            for trade in all_historical_trades[:50]:  # Last 50 most recent
                try:
                    from .execution_engine import TradeExecution
                    
                    trade_exec = TradeExecution(
                        pair=trade['pair'],
                        direction=trade['direction'],
                        entry_price=trade['entry_price'],
                        exit_price=trade['exit_price'],
                        stop_loss=0.0,  # Not stored in database
                        take_profit_1=0.0,  # Not stored in database
                        take_profit_2=0.0,  # Not stored in database
                        lot_size=trade['lot_size'],
                        ticket=trade['ticket'],
                        entry_time=datetime.fromisoformat(trade['entry_time'].replace('Z', '+00:00')) if trade['entry_time'] else None,
                        exit_time=datetime.fromisoformat(trade['exit_time'].replace('Z', '+00:00')) if trade['exit_time'] else None,
                        status='closed',
                        exit_price=trade['exit_price'],
                        pnl=trade['pnl']
                    )
                    self.execution_engine.closed_trades[trade['ticket']] = trade_exec
                except Exception as e:
                    logger.error(f"Error loading historical trade {trade.get('ticket')}: {e}")
            
            self.state.total_trades_all_time = len(all_historical_trades)
        except Exception as e:
            logger.error(f"[INIT] Error loading historical trades: {e}")
            self.all_historical_trades = []
        
        # State tracking
        self._stop_event = asyncio.Event()
        self._paused = False
        self.cycle_count = 0
        self._last_periodic_sync_cycle = 0  # Track when last periodic reconciliation ran
    
    async def start(self) -> None:
        """Start the trading bot main loop"""
        logger.info("Trading bot starting...")
        self.state.is_running = True
        self.config.is_active = True
        
        # Start database session
        try:
            db = get_database()
            account_info = mt5.account_info()
            starting_balance = account_info.balance if account_info else 0.0
            self.state.session_id = db.start_session(starting_balance)
        except Exception as e:
            logger.error(f"Error starting database session: {e}")
        
        # CRASH RECOVERY: Resync MT5 deal history with database
        # Ensures no trades were lost if bot crashed during trade persistence
        try:
            recovered = self.execution_engine.startup_recovery_resync()
            if recovered > 0:
                logger.info(f"🔧 [STARTUP] {recovered} trades recovered from crash")
                # Reload historical trades from database after recovery
                db = get_database()
                all_historical_trades = db.get_all_trades()
                self.all_historical_trades = all_historical_trades
                self.state.total_trades_all_time = len(all_historical_trades)
                logger.info(f"[STARTUP] Reloaded {len(all_historical_trades)} historical trades after recovery")
        except Exception as e:
            logger.error(f"[STARTUP] Crash recovery failed: {e}")
        
        try:
            while self.config.is_active:
                if self._paused:
                    await asyncio.sleep(self.CYCLE_INTERVAL)
                    continue
                
                try:
                    await self._trading_cycle()
                except Exception as e:
                    logger.error(f"Error in trading cycle: {e}")
                
                await asyncio.sleep(self.CYCLE_INTERVAL)
        
        except asyncio.CancelledError:
            logger.info("Bot cancelled")
        
        finally:
            self.state.is_running = False
            logger.info("Trading bot stopped")
    
    async def _trading_cycle(self) -> None:
        """Single trading cycle: analyze ALL pairs, select strongest signal, execute"""
        
        logger.info(f"[CYCLE-START] Beginning trading cycle")
        
        # Check if day has changed - reset daily counter
        now = datetime.now()
        if not hasattr(self, '_last_reset_date') or self._last_reset_date != now.date():
            self._last_reset_date = now.date()
            self.state.trades_today = 0
            logger.info(f"[DAILY-RESET] Trades per pair counter reset to 0 (new day: {now.date()})")
        
        # Update session status
        self._update_session_status()
        
        # Update metrics
        self._update_metrics()
        
        # Check if we should trade (skip in demo mode)
        if not self.config.demo_mode:
            try:
                is_trading_hours, session = self.session_filter.is_trading_hours()
            except Exception as e:
                logger.error(f"Session filter error: {e}")
                return
            
            if not is_trading_hours:
                logger.info(f"[CYCLE-BLOCK] Not trading hours (session: {session})")
                return
        else:
            logger.info(f"[CYCLE-DEMO] DEMO MODE - Bypassing session filter")
            session = "DEMO"
        
        logger.info(f"[CYCLE-ACTIVE] Trading active ({session}) - analyzing {len(self.config.trading_pairs)} pairs")
        
        # Increment cycle counter
        self.cycle_count += 1
        logger.debug(f"[CYCLE] Cycle #{self.cycle_count} starting")
        
        # PERIODIC RECONCILIATION: Every 6 hours (4320 cycles * 5 sec = 21600 sec)
        # Ensures no trades were lost due to broker API failures during runtime
        if self.cycle_count - self._last_periodic_sync_cycle >= 4320:
            try:
                self._last_periodic_sync_cycle = self.cycle_count
                recovered = self.execution_engine.periodic_reconciliation()
                if recovered > 0:
                    logger.warning(f"[PERIODIC-SYNC] ⚠️  {recovered} trades recovered during periodic reconciliation")
                    # Reload historical trades after recovery
                    db = get_database()
                    self.all_historical_trades = db.get_all_trades()
                    self.state.total_trades_all_time = len(self.all_historical_trades)
            except Exception as e:
                logger.error(f"[PERIODIC-SYNC] Error during periodic reconciliation: {e}")
        
        # CRITICAL: Sync closed trades BEFORE analyzing any pair
        # This ensures SL/TP hits are detected even for pairs at max trade limit
        try:
            closed = self.execution_engine.sync_closed_trades()
            if closed:
                logger.info(f"[CYCLE-SYNC] ✅ Found {len(closed)} trades closed by MT5 (SL/TP): {closed}")
                # Mark these pairs as recently closed for cool-down
                for ticket in closed:
                    # Find which pair this ticket belonged to
                    pair = None
                    for trade in self.execution_engine.closed_trades.values():
                        if hasattr(trade, 'ticket') and trade.ticket == ticket:
                            pair = trade.pair
                            break
                    if pair:
                        self._recently_closed_pairs[pair] = self.cycle_count
                        logger.info(f"[COOL-DOWN] {pair} marked for cool-down (cycle {self.cycle_count})")
        except Exception as e:
            logger.error(f"[CYCLE-SYNC] Error syncing closed trades: {e}")
        
        # Check if we already have max concurrent trades
        # Do this check ONCE before analyzing - no point analyzing if trade slot is full
        open_trades = self.execution_engine.get_open_trades()
        if len(open_trades) >= 1:
            logger.warning(f"[BLOCK-ALL] Max concurrent trades reached ({len(open_trades)}/1). Skipping analysis.")
            return
        
        # ANALYZE ALL PAIRS and collect valid signals
        # This ensures we pick the highest confidence signal, not the first one
        valid_signals = []
        
        for pair in self.config.trading_pairs:
            try:
                signal = await self._analyze_pair(pair)
                if signal:
                    valid_signals.append((pair, signal))
                    logger.info(f"[COLLECT] {pair} {signal.direction} added to signal pool (confidence: {signal.confidence})")
            except Exception as e:
                logger.error(f"Error analyzing {pair}: {e}")
        
        # SELECT BEST SIGNAL (highest confidence) and EXECUTE only that one
        if valid_signals:
            best_pair, best_signal = max(valid_signals, key=lambda x: x[1].confidence)
            logger.info(f"[SELECT] Best signal: {best_pair} {best_signal.direction} (confidence: {best_signal.confidence})")
            logger.info(f"[SELECT] Discarding {len(valid_signals) - 1} weaker signals")
            try:
                await self._execute_signal(best_pair, best_signal)
            except Exception as e:
                logger.error(f"Error executing best signal for {best_pair}: {e}")
        else:
            logger.info(f"[CYCLE-NO-SIGNALS] No valid signals generated from any pair")
        
        logger.info(f"[CYCLE-END] Trading cycle complete")
    
    async def _analyze_pair(self, pair: str):
        """Analyze a single pair and return signal if valid (without executing)"""
        
        logger.info(f"[ANALYZE-{pair}] Starting analysis")
        
        # Check if this pair was recently closed - prevent immediate re-entry
        if pair in self._recently_closed_pairs:
            cycles_ago = self.cycle_count - self._recently_closed_pairs[pair]
            if cycles_ago < self.config.min_cycles_between_closes:
                logger.warning(f"[BLOCK-{pair}] Pair closed {cycles_ago} cycles ago, waiting {self.config.min_cycles_between_closes - cycles_ago} more cycles before re-entry")
                return None
            else:
                # Cooldown period over, remove from tracking
                del self._recently_closed_pairs[pair]

        # Generate signal
        try:
            logger.info(f"[{pair}] Generating signal (threshold: {self.config.confluence_threshold})")
            signal = self.signal_engine.generate_signal(pair, self.config.confluence_threshold)
        except Exception as e:
            logger.error(f"[ERROR-{pair}] Signal generation error: {e}", exc_info=True)
            return None

        if signal is None:
            logger.info(f"[{pair}] No signal generated (below threshold or no alignment)")
            return None

        logger.info(f"[SIGNAL] {pair} {signal.direction} (confidence: {signal.confidence})")
        
        # Record signal in history with full details for frontend
        try:
            components = signal.components or {}
            signal_record = {
                "pair": pair,
                "direction": signal.direction,
                "confidence": signal.confidence,
                "strength": signal.confidence,
                "entry_price": 0.0,
                "timestamp": datetime.now().isoformat(),
                "notes": signal.m5_setup or "",
                "h1_bias": signal.h1_bias or "NEUTRAL",
                "m5_setup": signal.m5_setup or "NEUTRAL",
                "components": {
                    "h1_trend_score": components.get('h1_trend_score', 0),
                    "h1_trend_max": components.get('h1_trend_max', 40),
                    "m5_breakout_score": components.get('m5_breakout_score', 0),
                    "m5_breakout_max": components.get('m5_breakout_max', 30),
                    "rsi_score": components.get('rsi_score', 0),
                    "rsi_max": components.get('rsi_max', 20),
                    "volatility_score": components.get('volatility_score', 0),
                    "volatility_max": components.get('volatility_max', 10),
                    "rsi_status": components.get('rsi_status', 'NEUTRAL')
                }
            }
            self.state.recent_signals[pair] = signal_record
            logger.info(f"[RECORD] Signal recorded for {pair}")
        except Exception as e:
            logger.error(f"[ERROR] Failed to record signal: {e}", exc_info=True)
        
        # Check risk limits
        try:
            logger.debug(f"[{pair}] Validating trade entry")
            should_trade, reason = self.risk_manager.validate_trade_entry(
                pair=pair,
                stop_loss_pips=10,
                risk_percent=self.config.risk_per_trade,
                max_daily_loss_percent=self.config.max_daily_loss,
                max_drawdown_percent=self.config.max_drawdown,
                max_trades_today=self.config.max_trades_per_day
            )
            
            if not should_trade:
                logger.error(f"[BLOCK-{pair}] Trade REJECTED: {reason}")
                return None
            
            logger.info(f"✅ [APPROVED-{pair}] Risk validation PASSED")
            return signal
        
        except Exception as e:
            logger.error(f"Error in risk validation: {e}")
            return None
    
    async def _execute_signal(self, pair: str, signal) -> None:
        """Execute a validated signal for a specific pair"""
        
        logger.info(f"[EXECUTE] Executing {pair} {signal.direction} (confidence: {signal.confidence})")
        
        self.state.last_signal = f"{pair} {signal.direction}"
        self.state.last_signal_time = datetime.now()
        
        try:
            symbol_info = mt5.symbol_info(pair)
            if symbol_info is None:
                logger.error(f"Cannot fetch symbol info for {pair}")
                return
            
            current_price = symbol_info.bid if signal.direction == "BUY" else symbol_info.ask
            
            # Calculate lot size
            lot_size, notional = self.risk_manager.calculate_lot_size(pair, 10, self.config.risk_per_trade)
            
            logger.debug(f"[{pair}] Calculated lot size: {lot_size}L, notional: ${notional:.2f}")
            
            if lot_size <= 0:
                logger.warning(f"[BLOCK-{pair}] Invalid lot size: {lot_size}")
                return
            
            # Calculate SL and TP levels
            point = symbol_info.point
            pips_to_points = 10 if symbol_info.digits in [3, 5] else 1  # 5-digit or 3-digit symbols
            
            stop_loss_pips = 10  # 10 pip stop loss
            take_profit_pips = 12  # 12 pip take profit
            
            if signal.direction == "BUY":
                stop_loss = current_price - (stop_loss_pips * point * pips_to_points)
                take_profit = current_price + (take_profit_pips * point * pips_to_points)
            else:  # SELL
                stop_loss = current_price + (stop_loss_pips * point * pips_to_points)
                take_profit = current_price - (take_profit_pips * point * pips_to_points)
            
            logger.info(f"[EXEC-{pair}] Placing {signal.direction} order: {lot_size}L @ {current_price:.5f}, SL: {stop_loss:.5f} ({stop_loss_pips}pip), TP: {take_profit:.5f} ({take_profit_pips}pip)")
            
            # Place order
            success, message, ticket = self.execution_engine.place_market_order(
                pair=pair,
                direction=signal.direction,
                lot_size=lot_size,
                entry_price=current_price,
                stop_loss=stop_loss,
                take_profit_1=take_profit,
                take_profit_2=take_profit  # Use same TP for both (single TP level)
            )
            
            logger.info(f"[ORDER-RESULT-{pair}] Success={success}, Message={message}, Ticket={ticket}")
            
            if success:
                self.state.trades_today += 1
                self.state.active_trades += 1
                logger.info(f"🎉 [SUCCESS-{pair}] TRADE EXECUTED: {signal.direction} {lot_size}L @ {current_price:.5f} (Ticket #{ticket})")
            else:
                logger.error(f"❌ [FAILED-{pair}] Order execution failed: {message}")
        
        except Exception as e:
            logger.error(f"Error in execution: {e}")
    
    def _update_session_status(self) -> None:
        """Update current session status"""
        try:
            is_trading, session = self.session_filter.is_trading_hours()
            
            # Detect session change: if transitioning from CLOSED to OPEN, reset daily metrics
            if self.state.session == "CLOSED" and session != "CLOSED":
                logger.info(f"[SESSION-START] Transitioning from CLOSED to {session}, resetting daily metrics")
                # Reset daily tracking
                self.state.session_start_balance = 0  # Will be re-initialized in _update_metrics
                self.state.session_start_time = datetime.now()
                self.state.session_closed_pnl = 0.0
                self.state.max_equity_today = 0.0
                self.state.daily_pnl = 0.0
                self.state.trades_today = 0
            
            self.state.session = session
            if not is_trading:
                self.state.next_session_start = self.session_filter.get_next_session_start()
        except Exception as e:
            logger.error(f"Error updating session: {e}")
    
    def _update_metrics(self) -> None:
        """Update bot metrics from broker"""
        try:
            # Get current account equity
            account_info = mt5.account_info()
            if not account_info:
                return
            
            current_balance = account_info.balance if hasattr(account_info, 'balance') else 0
            current_equity = account_info.equity if hasattr(account_info, 'equity') else current_balance
            
            # Initialize session start if not set
            if self.state.session_start_balance == 0:
                self.state.session_start_balance = current_balance
                self.state.session_start_time = datetime.now()
                self.state.max_equity_today = current_equity
            
            # Track max equity for drawdown calculation
            if current_equity > self.state.max_equity_today:
                self.state.max_equity_today = current_equity
            
            # Calculate realized PnL from closed trades today
            closed_pnl_today = 0.0
            current_time = datetime.utcnow()  # Use UTC
            today_start = current_time.replace(hour=0, minute=0, second=0, microsecond=0)
            
            for ticket, trade in self.execution_engine.closed_trades.items():
                # Only count trades closed today
                if trade.exit_time and trade.exit_time >= today_start:
                    closed_pnl_today += trade.pnl if trade.pnl else 0
            
            self.state.session_closed_pnl = closed_pnl_today
            
            # Calculate unrealized PnL from open positions
            unrealized_pnl = 0.0
            open_trades = self.execution_engine.get_open_trades()
            for trade in open_trades:
                unrealized_pnl += trade.get('pnl', 0)
            
            # Total daily P&L = realized + unrealized
            self.state.daily_pnl = self.state.session_closed_pnl + unrealized_pnl
            
            logger.debug(f"Metrics: Balance={current_balance}, Equity={current_equity}, DailyPnL={self.state.daily_pnl} (Closed={self.state.session_closed_pnl}, Unrealized={unrealized_pnl})")
            
            # Save daily equity snapshot to database (once per day)
            try:
                today = current_time.strftime('%Y-%m-%d')
                if not hasattr(self, '_last_equity_save_date') or self._last_equity_save_date != today:
                    db = get_database()
                    db.save_daily_equity(today, current_equity, self.state.daily_pnl)
                    self._last_equity_save_date = today
            except Exception as e:
                logger.error(f"Error saving daily equity: {e}")
            
            # Update active trade count
            self.state.active_trades = len(open_trades)
            
        except Exception as e:
            logger.error(f"Error updating metrics: {e}")
    
    def stop(self) -> None:
        """Stop the trading bot"""
        logger.info("Stopping trading bot...")
        self.config.is_active = False
        self.state.is_running = False
        
        # Close database session
        try:
            if self.state.session_id > 0:
                db = get_database()
                account_info = mt5.account_info()
                ending_balance = account_info.balance if account_info else 0.0
                trades_count = len(self.execution_engine.closed_trades)
                db.end_session(self.state.session_id, ending_balance, trades_count)
                logger.info(f"[DB] Session #{self.state.session_id} closed")
        except Exception as e:
            logger.error(f"Error closing database session: {e}")
    
    def pause(self) -> None:
        """Pause trading (stop new entries, keep exits)"""
        logger.info("Pausing trading...")
        self._paused = True
    
    def resume(self) -> None:
        """Resume trading"""
        logger.info("Resuming trading...")
        self._paused = False
    
    def get_all_closed_trades(self):
        """Get ALL historical closed trades from database (not just memory)
        
        This ensures AnalyticsEngine has complete history for proper metrics calculation.
        Execution_engine.closed_trades only has last 50 for memory efficiency.
        """
        try:
            if hasattr(self, 'all_historical_trades'):
                return self.all_historical_trades
            else:
                # Fallback: load from database
                db = get_database()
                return db.get_all_trades()
        except Exception as e:
            logger.error(f"Error getting all closed trades: {e}")
            return []
    
    def get_state(self) -> BotState:
        """Get current bot state"""
        return self.state
    
    def update_config(self, **kwargs) -> None:
        """Update bot configuration"""
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
                logger.info(f"Updated config: {key} = {value}")
    
    def get_config(self) -> BotConfig:
        """Get current bot configuration"""
        return self.config
    
    def kill_switch(self) -> None:
        """Emergency stop - closes all positions"""
        logger.warning("KILL SWITCH ACTIVATED - Closing all positions")
        try:
            open_trades = self.execution_engine.get_open_trades()
            for trade in open_trades:
                self.execution_engine.close_position(trade['ticket'], reason="kill_switch")
        except Exception as e:
            logger.error(f"Error in kill switch: {e}")
        finally:
            self.stop()
