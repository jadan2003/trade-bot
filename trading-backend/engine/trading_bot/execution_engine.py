"""
Execution Engine - Order placement, management, and execution logic
Handles entry, partial TP, trailing stops, and order closure
"""

import logging
import MetaTrader5 as mt5
from typing import Dict, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta

from ..database import get_database

logger = logging.getLogger(__name__)


@dataclass
class TradeExecution:
    """Trade execution record"""
    pair: str
    direction: str
    entry_price: float
    stop_loss: float
    take_profit_1: float
    take_profit_2: float
    lot_size: float
    ticket: int = 0
    entry_time: datetime = None
    status: str = "pending"  # pending, open, tp1_closed, tp2_closed, sl_closed, manual_close
    exit_price: float = 0.0
    exit_time: datetime = None
    pnl: float = 0.0


class ExecutionEngine:
    """Execute and manage trades"""
    
    # Slippage and spread filter (pips)
    MAX_SPREAD = 3.0
    MAX_SLIPPAGE = 2.0
    
    def __init__(self, broker):
        """Initialize execution engine with broker connection"""
        self.broker = broker
        self.active_trades: Dict[int, TradeExecution] = {}  # ticket -> TradeExecution
        self.closed_trades: Dict[int, TradeExecution] = {}  # ticket -> closed TradeExecution (last 50)
        self.max_closed_history = 50
    
    def place_market_order(
        self,
        pair: str,
        direction: str,
        lot_size: float,
        entry_price: float,
        stop_loss: float,
        take_profit_1: float,
        take_profit_2: float,
        slippage_pips: float = 1.0
    ) -> Tuple[bool, str, int]:
        """
        Place a market order with stops and targets
        
        Returns: (success, message, ticket)
        """
        try:
            # Validate spread
            if not self._check_spread(pair):
                return False, f"Spread too wide for {pair}", 0
            
            # Prepare request
            symbol_info = mt5.symbol_info(pair)
            if symbol_info is None:
                return False, f"Symbol {pair} not found", 0
            
            current_price = symbol_info.ask if direction == "BUY" else symbol_info.bid
            
            # Apply slippage tolerance
            if direction == "BUY":
                order_price = current_price + (slippage_pips * symbol_info.point * 10)
            else:
                order_price = current_price - (slippage_pips * symbol_info.point * 10)
            
            # Build request
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": pair,
                "volume": lot_size,
                "type": mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL,
                "price": order_price,
                "sl": stop_loss,
                "tp": take_profit_1,  # First TP
                "deviation": int(slippage_pips * 10),
                "magic": 12345,
                "comment": f"JIBU-{direction}-{pair}",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_FOK,  # Changed from IOC to FOK (more widely supported)
            }
            
            # Send order
            result = mt5.order_send(request)
            
            if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
                error_msg = "Unknown error"
                if result:
                    error_msg = f"RetCode: {result.retcode}, Result: {result}"
                    # Check for AutoTrading disabled specifically
                    if result.retcode == 10027:
                        error_msg = "AUTOTRADING_DISABLED: Enable AutoTrading in MT5 Terminal (Tools > Options > Expert Advisors > Allow automated trading)"
                return False, f"{error_msg}", 0
            
            ticket = result.order
            
            # Track execution
            execution = TradeExecution(
                pair=pair,
                direction=direction,
                entry_price=order_price,
                stop_loss=stop_loss,
                take_profit_1=take_profit_1,
                take_profit_2=take_profit_2,
                lot_size=lot_size,
                ticket=ticket,
                entry_time=datetime.now(),
                status="open"
            )
            self.active_trades[ticket] = execution
            
            logger.info(f"Trade opened: {pair} {direction} {lot_size}L at {order_price}")
            return True, f"Order placed: {ticket}", ticket
            
        except Exception as e:
            logger.error(f"Error placing order: {e}")
            return False, f"Exception: {str(e)}", 0
    
    def close_partial_position(
        self,
        ticket: int,
        close_percent: float = 0.5
    ) -> Tuple[bool, str]:
        """
        Close a portion of an open trade (partial TP)
        
        Returns: (success, message)
        """
        try:
            if ticket not in self.active_trades:
                return False, f"Ticket {ticket} not found in active trades"
            
            trade_exec = self.active_trades[ticket]
            position = self._get_position(ticket)
            
            if position is None:
                return False, f"Position {ticket} not found on broker"
            
            # Calculate close volume
            volume_to_close = position['volume'] * close_percent
            volume_to_close = round(volume_to_close, 2)
            
            if volume_to_close <= 0:
                return False, "Invalid close volume"
            
            # Build close request
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": trade_exec.pair,
                "volume": volume_to_close,
                "type": mt5.ORDER_TYPE_SELL if position['type'] == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY,
                "position": ticket,
                "deviation": 10,
                "magic": 12345,
                "comment": f"PARTIAL-CLOSE-{ticket}",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            result = mt5.order_send(request)
            
            if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
                return False, f"Close failed: {result}"
            
            # Update tracking
            if close_percent >= 0.95:
                trade_exec.status = "tp1_closed"
            
            logger.info(f"Partial close: {ticket} ({close_percent*100:.0f}%)")
            return True, f"Partial closed: {volume_to_close}L"
            
        except Exception as e:
            logger.error(f"Error closing position: {e}")
            return False, str(e)
    
    def close_position(
        self,
        ticket: int,
        reason: str = "manual"
    ) -> Tuple[bool, str]:
        """
        Close entire position by ticket (manual close)
        
        Returns: (success, message)
        """
        try:
            logger.info(f"[CLOSE] Attempting to close ticket {ticket}")
            
            # Get position from MT5
            position = self._get_position(ticket)
            if position is None:
                logger.error(f"[CLOSE] Position {ticket} not found on broker")
                return False, f"Position {ticket} not found on broker"
            
            logger.info(f"[CLOSE] Found position: {position}")
            
            # Build close request - opposite of current position
            close_type = mt5.ORDER_TYPE_SELL if position['type'] == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": position['symbol'],
                "volume": position['volume'],
                "type": close_type,
                "position": ticket,
                "deviation": 10,
                "magic": 12345,
                "comment": f"CLOSE-{reason}",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_FOK,
            }
            
            logger.info(f"[CLOSE] Sending close order: {request}")
            result = mt5.order_send(request)
            
            if result is None:
                logger.error(f"[CLOSE] order_send returned None")
                return False, "Order send returned None"
            
            logger.info(f"[CLOSE] Order result: retcode={result.retcode}, deal={result.deal}, order={result.order}")
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                error_msg = f"Close failed: retcode={result.retcode}, comment={mt5.last_error()}"
                logger.error(f"[CLOSE] {error_msg}")
                return False, error_msg
            
            # Update internal tracking if trade exists
            if ticket in self.active_trades:
                trade_exec = self.active_trades[ticket]
                
                # Record exit info
                trade_exec.exit_price = position['price_current']
                trade_exec.exit_time = datetime.now()
                
                # Calculate PnL
                if trade_exec.direction == "BUY":
                    trade_exec.pnl = (position['price_current'] - trade_exec.entry_price) * (trade_exec.lot_size * 100000)
                else:
                    trade_exec.pnl = (trade_exec.entry_price - position['price_current']) * (trade_exec.lot_size * 100000)
                
                # Update status
                if reason == "sl_hit":
                    trade_exec.status = "sl_closed"
                elif reason == "tp_hit":
                    trade_exec.status = "tp2_closed"
                else:
                    trade_exec.status = "manual_close"
                
                # Save to database FIRST - must persist before moving to memory
                try:
                    db = get_database()
                    trade_data = {
                        'ticket': ticket,
                        'pair': trade_exec.pair,
                        'direction': trade_exec.direction,
                        'entry_price': trade_exec.entry_price,
                        'exit_price': trade_exec.exit_price,
                        'lot_size': trade_exec.lot_size,
                        'pnl': trade_exec.pnl,
                        'strategy': 'CONFLUENT',
                        'entry_time': trade_exec.entry_time.isoformat() + "Z" if trade_exec.entry_time else None,  # UTC
                        'exit_time': trade_exec.exit_time.isoformat() + "Z" if trade_exec.exit_time else None,  # UTC
                        'entry_hour': trade_exec.entry_time.hour if trade_exec.entry_time else None,
                        'day_of_week': trade_exec.entry_time.strftime('%A') if trade_exec.entry_time else None,
                    }
                    db.save_trade(trade_data)
                except Exception as e:
                    logger.critical(f"[CLOSE] CRITICAL: Failed to persist trade {ticket} to database: {e}")
                    return False, f"Database write failed - trade NOT closed locally: {e}"
                
                # Move to closed trades ONLY AFTER successful DB persistence
                self.closed_trades[ticket] = trade_exec
                logger.info(f"[CLOSE] Moved ticket {ticket} to closed_trades (now {len(self.closed_trades)} closed trades)")
                
                # Keep only last 50 closed trades
                if len(self.closed_trades) > self.max_closed_history:
                    oldest_ticket = min(self.closed_trades.keys(), 
                                       key=lambda k: self.closed_trades[k].exit_time or datetime.now())
                    del self.closed_trades[oldest_ticket]
                    logger.debug(f"[CLOSE] Removed oldest closed trade {oldest_ticket}, keeping max {self.max_closed_history}")
                
                # Remove from active trades
                del self.active_trades[ticket]
                logger.info(f"[CLOSE] Removed ticket {ticket} from active trades (now {len(self.active_trades)} active)")
            
            pnl_value = trade_exec.pnl if 'trade_exec' in locals() and hasattr(trade_exec, 'pnl') else 'N/A'
            logger.info(f"[CLOSE] ✅ Position {ticket} closed successfully ({reason}), PnL: {pnl_value}")
            return True, f"Closed: {ticket}"
            
        except Exception as e:
            logger.error(f"[CLOSE] Exception closing position {ticket}: {e}", exc_info=True)
            return False, str(e)
    
    def get_closed_trades(self, limit: int = 20) -> list:
        """Get recently closed trades"""
        try:
            closed_list = []
            for ticket, trade in sorted(self.closed_trades.items(), 
                                       key=lambda x: x[1].exit_time or datetime.now(), 
                                       reverse=True)[:limit]:
                closed_list.append({
                    'ticket': ticket,
                    'pair': trade.pair,
                    'direction': trade.direction,
                    'entry_price': trade.entry_price,
                    'exit_price': trade.exit_price,
                    'current_price': trade.exit_price,
                    'volume': trade.lot_size,
                    'sl': trade.stop_loss,
                    'tp': trade.take_profit_1,
                    'pnl': round(trade.pnl, 2),
                    'pnl_percent': round((trade.pnl / (abs(trade.entry_price) * trade.lot_size * 100000)) * 100, 2) if trade.entry_price else 0,
                    'status': trade.status,
                    'exit_time': trade.exit_time.isoformat() if trade.exit_time else None
                })
            return closed_list
        except Exception as e:
            logger.error(f"Error getting closed trades: {e}")
            return []
    def update_trailing_stop(
        self,
        ticket: int,
        trailing_distance: float
    ) -> Tuple[bool, str]:
        """
        Update stop loss with trailing logic
        (Move SL up by X pips when price moves in favor)
        
        Returns: (success, message)
        """
        try:
            position = self._get_position(ticket)
            if position is None:
                return False, f"Position {ticket} not found"
            
            symbol_info = mt5.symbol_info(position['symbol'])
            if symbol_info is None:
                return False, f"Symbol {position['symbol']} not found"
            
            current_price = symbol_info.bid if position['type'] == mt5.ORDER_TYPE_BUY else symbol_info.ask
            sl_distance = trailing_distance * symbol_info.point * 10
            
            # Calculate new SL
            if position['type'] == mt5.ORDER_TYPE_BUY:
                new_sl = current_price - sl_distance
                # Only move SL up (closer to price)
                if new_sl > position['sl']:
                    new_sl_valid = new_sl
                else:
                    return True, "SL already optimal"
            else:  # SELL
                new_sl = current_price + sl_distance
                # Only move SL down (closer to price for shorts)
                if new_sl < position['sl']:
                    new_sl_valid = new_sl
                else:
                    return True, "SL already optimal"
            
            # Build modify request
            request = {
                "action": mt5.TRADE_ACTION_SLTP,
                "position": ticket,
                "sl": new_sl_valid,
                "tp": position['tp'],
                "magic": 12345,
                "comment": "TRAILING-STOP",
            }
            
            result = mt5.order_send(request)
            
            if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
                return False, f"Modify failed: {result}"
            
            logger.info(f"Trailing stop updated: {ticket} new SL: {new_sl_valid}")
            return True, "SL updated"
            
        except Exception as e:
            logger.error(f"Error updating trailing stop: {e}")
            return False, str(e)
    
    def sync_closed_trades(self):
        """
        Sync closed trades from MT5 - moves trades that closed in MT5 to closed_trades
        Called periodically to track SL/TP hits and manual closes by MT5
        Returns: list of tickets that were just closed
        """
        just_closed = []
        try:
            # Get current open positions from MT5
            open_positions = mt5.positions_get()
            open_tickets = set(pos.ticket for pos in (open_positions or []))
            
            # FIRST: Check bot's tracked trades that are no longer open
            closed_tickets = [t for t in self.active_trades.keys() if t not in open_tickets]
            
            if closed_tickets:
                logger.info(f"[SYNC] Found {len(closed_tickets)} bot-tracked trades that closed: {closed_tickets}")
            
            for ticket in closed_tickets:
                try:
                    trade_exec = self.active_trades[ticket]
                    
                    # Get the deal from MT5 history
                    deals = mt5.history_deals_get(ticket, ticket)
                    if deals:
                        # Get the last deal (the close deal)
                        last_deal = deals[-1]
                        trade_exec.exit_price = last_deal.price
                        trade_exec.exit_time = datetime.utcfromtimestamp(last_deal.time)
                        
                        # Determine how it closed
                        if hasattr(last_deal, 'comment'):
                            comment = last_deal.comment.lower()
                            if 'tp' in comment or 'take profit' in comment:
                                trade_exec.status = "tp_closed"
                            elif 'sl' in comment or 'stop' in comment:
                                trade_exec.status = "sl_closed"
                            else:
                                trade_exec.status = "closed"
                        else:
                            trade_exec.status = "closed"
                        
                        # Calculate final P&L
                        if trade_exec.direction == "BUY":
                            trade_exec.pnl = (trade_exec.exit_price - trade_exec.entry_price) * (trade_exec.lot_size * 100000)
                        else:
                            trade_exec.pnl = (trade_exec.entry_price - trade_exec.exit_price) * (trade_exec.lot_size * 100000)
                        
                        trade_exec.pnl_percent = (trade_exec.pnl / (trade_exec.entry_price * trade_exec.lot_size * 100000)) * 100
                        
                        # Move to closed trades
                        self.closed_trades[ticket] = trade_exec
                        del self.active_trades[ticket]
                        just_closed.append(ticket)
                        
                        logger.info(f"[CLOSED] Ticket #{ticket} {trade_exec.pair} {trade_exec.direction}: {trade_exec.status}, PnL: {trade_exec.pnl:.2f} ({trade_exec.pnl_percent:.2f}%)")
                
                except Exception as e:
                    logger.error(f"Error processing closed trade {ticket}: {e}")
            
            # SECOND: also check MT5 history for ANY recent closed deals
            # This catches manually closed trades or trades closed before the bot started
            try:
                now = datetime.now()
                past = now - timedelta(hours=24)  # Last 24 hours
                
                all_deals = mt5.history_deals_get(past, now)
                logger.info(f"[HISTORY-SCAN] MT5 returned {len(all_deals) if all_deals else 0} deals from last 24h")
                
                if all_deals:
                    logger.debug(f"[SCAN] Checking {len(all_deals)} deals from MT5 history")
                    print(f"\n=== DEAL HISTORY SCAN ===")
                    print(f"Found {len(all_deals)} deals from {past} to {now}")
                    
                    for i, deal in enumerate(all_deals[:10]):  # Show first 10
                        print(f"Deal {i}: ticket={deal.ticket}, symbol={deal.symbol}, type={deal.type}, volume={deal.volume}, price={deal.price}, comment={deal.comment if hasattr(deal, 'comment') else 'N/A'}")
                    
                    # Sort deals by time
                    all_deals_sorted = sorted(all_deals, key=lambda x: getattr(x, 'time', 0))
                    
                    # Group all deals by symbol and sort by time
                    deals_by_symbol = {}
                    for deal in all_deals_sorted:
                        symbol = getattr(deal, 'symbol', '')
                        if symbol and symbol != '':
                            if symbol not in deals_by_symbol:
                                deals_by_symbol[symbol] = []
                            deals_by_symbol[symbol].append(deal)
                    
                    # For each symbol, pair opening and closing deals
                    for symbol, symbol_deals in deals_by_symbol.items():
                        # Sort by time to ensure chronological order
                        symbol_deals_sorted = sorted(symbol_deals, key=lambda x: getattr(x, 'time', 0))
                        
                        # Process pairs: first get all entries and exits
                        entries = []  # (index, deal) for entry deals
                        exits = []    # (index, deal) for exit deals
                        
                        for i, deal in enumerate(symbol_deals_sorted):
                            deal_entry = getattr(deal, 'entry', -1)
                            if deal_entry == 0:  # Opening
                                entries.append((i, deal))
                            elif deal_entry == 1:  # Closing
                                exits.append((i, deal))
                        
                        # Pair them: first entry with first exit, etc
                        for (_, entry_deal), (_, exit_deal) in zip(entries, exits):
                            ticket = getattr(exit_deal, 'ticket', None)
                            if not ticket or ticket in self.closed_trades or ticket in self.active_trades:
                                continue
                            
                            entry_price = getattr(entry_deal, 'price', 0)
                            exit_price = getattr(exit_deal, 'price', 0)
                            open_type = getattr(entry_deal, 'type', -1)
                            open_volume = getattr(entry_deal, 'volume', 0.01)
                            
                            # Create trade record
                            trade_record = TradeExecution(
                                pair=symbol,
                                direction="BUY" if open_type == 0 else "SELL",
                                lot_size=open_volume,
                                entry_price=entry_price,
                                exit_price=exit_price,
                                stop_loss=0,
                                take_profit_1=0,
                                take_profit_2=0,
                                ticket=ticket
                            )
                            
                            # Calculate PnL correctly using MT5's tick_value
                            # This gives us PnL in the account currency (KES)
                            try:
                                symbol_info = mt5.symbol_info(symbol)
                                if symbol_info:
                                    tick_value = symbol_info.trade_tick_value
                                    # Determine pip multiplier based on decimal places
                                    # USD pairs: 4 decimals → multiply by 10000
                                    # JPY pairs: 2 decimals → multiply by 100
                                    point = symbol_info.point  # This is 0.0001 for 4-decimal, 0.01 for 2-decimal
                                    pip_multiplier = 1 / point if point > 0 else 10000
                                    
                                    if open_type == 0:  # BUY
                                        pips = (exit_price - entry_price) * pip_multiplier
                                    else:  # SELL
                                        pips = (entry_price - exit_price) * pip_multiplier
                                    
                                    # PnL = pips * volume * tick_value * pip_size
                                    # tick_value already includes the pip value for the account currency
                                    trade_record.pnl = pips * open_volume * tick_value
                                else:
                                    # Fallback if symbol_info not available
                                    if open_type == 0:  # BUY
                                        price_diff = exit_price - entry_price
                                    else:  # SELL
                                        price_diff = entry_price - exit_price
                                    trade_record.pnl = price_diff * open_volume * 100000
                            except Exception as e:
                                logger.warning(f"Could not calculate PnL using tick_value for {symbol}: {e}")
                                # Fallback calculation
                                if open_type == 0:  # BUY
                                    price_diff = exit_price - entry_price
                                else:  # SELL
                                    price_diff = entry_price - exit_price
                                trade_record.pnl = price_diff * open_volume * 100000
                            
                            # Also set TP/SL to 0 with clear notes
                            # Note: SL and TP values are not available in closed deal history
                            # These are only stored on live positions, not in deal records
                            
                            # Determine close reason
                            exit_comment = getattr(exit_deal, 'comment', '').lower()
                            if 'tp' in exit_comment:
                                trade_record.status = "tp_closed"
                            elif 'sl' in exit_comment:
                                trade_record.status = "sl_closed"
                            else:
                                trade_record.status = "closed"
                            
                            # Save to database FIRST - must persist before moving to memory
                            try:
                                db = get_database()
                                entry_timestamp = datetime.utcfromtimestamp(entry_deal.time_msc / 1000) if hasattr(entry_deal, 'time_msc') else datetime.utcnow()
                                exit_timestamp = datetime.utcfromtimestamp(exit_deal.time_msc / 1000) if hasattr(exit_deal, 'time_msc') else datetime.utcnow()
                                
                                trade_data = {
                                    'ticket': ticket,
                                    'pair': symbol,
                                    'direction': trade_record.direction,
                                    'entry_price': entry_price,
                                    'exit_price': exit_price,
                                    'lot_size': open_volume,
                                    'pnl': trade_record.pnl,
                                    'strategy': 'CONFLUENT',
                                    'entry_time': entry_timestamp.isoformat() + "Z",  # UTC
                                    'exit_time': exit_timestamp.isoformat() + "Z",  # UTC
                                    'entry_hour': entry_timestamp.hour,
                                    'day_of_week': entry_timestamp.strftime('%A'),
                                }
                                db.save_trade(trade_data)
                            except Exception as e:
                                logger.error(f"[HISTORY] Failed to persist trade {ticket} to database: {e}")
                                continue  # Don't move to memory if DB save failed
                            
                            # Move to closed trades ONLY AFTER successful DB persistence
                            self.closed_trades[ticket] = trade_record
                            just_closed.append(ticket)
                            
                            logger.info(f"[HISTORY] {symbol} {trade_record.direction}: {entry_price}→{exit_price} Vol={open_volume} PnL={trade_record.pnl:.4f}")
            
            except Exception as e:
                logger.error(f"[HISTORY] Error scanning MT5 deals: {e}")
            
            return just_closed
        
        except Exception as e:
            logger.error(f"Error syncing closed trades: {e}", exc_info=True)
            return []
    
    def startup_recovery_resync(self) -> int:
        """
        On bot startup: Ensure no trades were lost during crash.
        
        Compare MT5 deal history against database.
        If trades exist in MT5 but not in DB, insert them.
        
        Returns: number of trades recovered
        """
        try:
            logger.info("[RECOVERY] Starting crash recovery - comparing MT5 deals to database...")
            
            db = get_database()
            
            # Load trades currently in database
            db_trades = db.get_all_trades()
            db_tickets = set(t['ticket'] for t in db_trades)
            logger.info(f"[RECOVERY] Database has {len(db_tickets)} trades")
            
            # Determine scan window: from last known exit_time in DB forward to now
            # This is INSTITUTIONAL GRADE: finds ANY gap, no matter how long
            now = datetime.utcnow()
            epsilon = timedelta(seconds=1)  # Overlap by 1 second to catch simultaneous trades
            
            # Find the last exit_time in database
            if db_trades:
                # Get max exit_time from all trades
                try:
                    last_exit_times = [
                        datetime.fromisoformat(t['exit_time'].replace('Z', '+00:00'))
                        for t in db_trades
                        if t['exit_time']
                    ]
                    past = (max(last_exit_times) - epsilon) if last_exit_times else now - timedelta(days=30)
                    logger.info(f"[RECOVERY] SCANNING FROM LAST KNOWN TRADE (with 1s epsilon): {past.isoformat()} → {now.isoformat()}")
                except Exception as e:
                    logger.warning(f"[RECOVERY] Could not parse last trade time, falling back to 30-day window: {e}")
                    past = now - timedelta(days=30)
            else:
                # Cold start: database empty, scan last 30 days
                past = now - timedelta(days=30)
                logger.info(f"[RECOVERY] Database empty (cold start), scanning last 30 days: {past.isoformat()} → {now.isoformat()}")
            
            try:
                all_deals = mt5.history_deals_get(past, now)
                if not all_deals:
                    logger.info("[RECOVERY] No MT5 deals found since last known trade")
                    return 0
                    
                logger.info(f"[RECOVERY] MT5 history has {len(all_deals)} deals since recovery window start")
            except Exception as e:
                logger.error(f"[RECOVERY] Could not load MT5 history: {e}")
                return 0
            
            # Group deals by symbol and identify entry/exit pairs
            deals_by_symbol = {}
            for deal in all_deals:
                symbol = getattr(deal, 'symbol', '')
                if symbol:
                    if symbol not in deals_by_symbol:
                        deals_by_symbol[symbol] = []
                    deals_by_symbol[symbol].append(deal)
            
            recovered_count = 0
            
            # For each symbol, pair entry/exit deals and recover missing ones
            for symbol, symbol_deals in deals_by_symbol.items():
                # Sort by time
                symbol_deals_sorted = sorted(symbol_deals, key=lambda x: getattr(x, 'time', 0))
                
                # Split into entries (entry=0) and exits (entry=1)
                entries = [(i, d) for i, d in enumerate(symbol_deals_sorted) if getattr(d, 'entry', -1) == 0]
                exits = [(i, d) for i, d in enumerate(symbol_deals_sorted) if getattr(d, 'entry', -1) == 1]
                
                # Pair them: first entry with first exit, etc
                for (_, entry_deal), (_, exit_deal) in zip(entries, exits):
                    ticket = getattr(exit_deal, 'ticket', None)
                    
                    # Skip if already in database or currently open
                    if not ticket or ticket in db_tickets or ticket in self.active_trades or ticket in self.closed_trades:
                        continue
                    
                    # Extract trade details
                    entry_price = getattr(entry_deal, 'price', 0)
                    exit_price = getattr(exit_deal, 'price', 0)
                    open_type = getattr(entry_deal, 'type', -1)
                    open_volume = getattr(entry_deal, 'volume', 0.01)
                    
                    # Calculate PnL using tick_value
                    pnl = 0.0
                    try:
                        symbol_info = mt5.symbol_info(symbol)
                        if symbol_info:
                            tick_value = symbol_info.trade_tick_value
                            point = symbol_info.point
                            pip_multiplier = 1 / point if point > 0 else 10000
                            
                            if open_type == 0:  # BUY
                                pips = (exit_price - entry_price) * pip_multiplier
                            else:  # SELL
                                pips = (entry_price - exit_price) * pip_multiplier
                            
                            pnl = pips * open_volume * tick_value
                        else:
                            # Fallback
                            pnl = (exit_price - entry_price) * open_volume * 100000
                    except Exception as e:
                        logger.warning(f"[RECOVERY] Could not calculate PnL for {symbol}: {e}")
                        pnl = (exit_price - entry_price) * open_volume * 100000
                    
                    # Determine close reason
                    exit_comment = getattr(exit_deal, 'comment', '').lower ()
                    if 'tp' in exit_comment:
                        status = "tp_closed"
                    elif 'sl' in exit_comment:
                        status = "sl_closed"
                    else:
                        status = "closed"
                    
                    # Convert timestamps
                    entry_timestamp = datetime.utcfromtimestamp(entry_deal.time_msc / 1000) if hasattr(entry_deal, 'time_msc') else datetime.utcfromtimestamp(entry_deal.time) if hasattr(entry_deal, 'time') else datetime.utcnow()
                    exit_timestamp = datetime.utcfromtimestamp(exit_deal.time_msc / 1000) if hasattr(exit_deal, 'time_msc') else datetime.utcfromtimestamp(exit_deal.time) if hasattr(exit_deal, 'time') else datetime.utcnow()
                    
                    # Save to database
                    trade_data = {
                        'ticket': ticket,
                        'pair': symbol,
                        'direction': "BUY" if open_type == 0 else "SELL",
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'lot_size': open_volume,
                        'pnl': pnl,
                        'strategy': 'CONFLUENT',
                        'entry_time': entry_timestamp.isoformat() + "Z",
                        'exit_time': exit_timestamp.isoformat() + "Z",
                        'entry_hour': entry_timestamp.hour,
                        'day_of_week': entry_timestamp.strftime('%A'),
                    }
                    
                    try:
                        saved = db.save_trade(trade_data)
                        if saved:
                            logger.info(f"[RECOVERY] ✅ Recovered {symbol} {trade_data['direction']} ticket #{ticket}: PnL={pnl:.2f}")
                            recovered_count += 1
                        else:
                            logger.debug(f"[RECOVERY] Trade {ticket} already exists (idempotent)")
                    except Exception as e:
                        logger.error(f"[RECOVERY] Failed to save recovered trade {ticket}: {e}")
            
            logger.info(f"[RECOVERY] Crash recovery complete: {recovered_count} trades recovered and persisted")
            return recovered_count
            
        except Exception as e:
            logger.error(f"[RECOVERY] Crash recovery failed: {e}", exc_info=True)
            return 0
    
    def get_open_trades(self) -> list:
        """Get all open positions from broker"""
        try:
            # DON'T sync here - already synced at cycle start
            # Just query current positions
            positions = mt5.positions_get()
            if positions is None:
                return []
            
            trades = []
            for pos in positions:
                trade_dict = {
                    'ticket': pos.ticket,
                    'pair': pos.symbol,
                    'direction': 'BUY' if pos.type == mt5.ORDER_TYPE_BUY else 'SELL',
                    'volume': pos.volume,
                    'entry_price': pos.price_open,
                    'current_price': pos.price_current,
                    'sl': pos.sl,
                    'tp': pos.tp,
                    'pnl': pos.profit,
                    'pnl_percent': (pos.profit / (pos.price_open * pos.volume * 100000)) * 100
                }
                trades.append(trade_dict)
            
            return trades
            
        except Exception as e:
            logger.error(f"Error getting open trades: {e}")
            return []
    
    def _check_spread(self, pair: str) -> bool:
        """Check if spread is acceptable for trading"""
        try:
            symbol_info = mt5.symbol_info(pair)
            if symbol_info is None:
                return False
            
            spread = (symbol_info.ask - symbol_info.bid) / symbol_info.point / 10
            
            if spread > self.MAX_SPREAD:
                logger.warning(f"Spread too wide for {pair}: {spread} pips")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking spread: {e}")
            return False
    
    def _get_position(self, ticket: int) -> Optional[Dict]:
        """Get position details from broker"""
        try:
            position = mt5.positions_get(ticket=ticket)
            if position is None or len(position) == 0:
                return None
            
            pos = position[0]
            return {
                'ticket': pos.ticket,
                'symbol': pos.symbol,
                'type': pos.type,
                'volume': pos.volume,
                'price_open': pos.price_open,
                'price_current': pos.price_current,
                'sl': pos.sl,
                'tp': pos.tp,
                'profit': pos.profit,
            }
            
        except Exception as e:
            logger.error(f"Error getting position: {e}")
            return None
    
    def periodic_reconciliation(self) -> int:
        """
        Periodic reconciliation task - runs every 6 hours during runtime.
        Ensures no trades were lost due to broker API failures or network issues.
        
        Returns: number of trades recovered (should be 0 for healthy system)
        """
        try:
            logger.info("[PERIODIC-SYNC] Running periodic reconciliation check...")
            
            db = get_database()
            db_trades = db.get_all_trades()
            db_tickets = set(t['ticket'] for t in db_trades)
            
            # Load MT5 deals from the last hour (lightweight check)
            now = datetime.utcnow()
            past = now - timedelta(hours=1)
            epsilon = timedelta(seconds=1)
            
            try:
                all_deals = mt5.history_deals_get(past - epsilon, now)
                if not all_deals:
                    logger.debug("[PERIODIC-SYNC] No recent deals found in last hour")
                    return 0
            except Exception as e:
                logger.warning(f"[PERIODIC-SYNC] Could not load MT5 history: {e}")
                return 0
            
            # Group deals by symbol
            deals_by_symbol = {}
            for deal in all_deals:
                symbol = getattr(deal, 'symbol', '')
                if symbol:
                    if symbol not in deals_by_symbol:
                        deals_by_symbol[symbol] = []
                    deals_by_symbol[symbol].append(deal)
            
            recovered_count = 0
            
            # Check for missing trades
            for symbol, symbol_deals in deals_by_symbol.items():
                symbol_deals_sorted = sorted(symbol_deals, key=lambda x: getattr(x, 'time', 0))
                
                entries = [(i, d) for i, d in enumerate(symbol_deals_sorted) if getattr(d, 'entry', -1) == 0]
                exits = [(i, d) for i, d in enumerate(symbol_deals_sorted) if getattr(d, 'entry', -1) == 1]
                
                for (_, entry_deal), (_, exit_deal) in zip(entries, exits):
                    ticket = getattr(exit_deal, 'ticket', None)
                    
                    # Skip if already in database or currently open
                    if not ticket or ticket in db_tickets or ticket in self.active_trades or ticket in self.closed_trades:
                        continue
                    
                    # Found a missing trade - recover it
                    logger.warning(f"[PERIODIC-SYNC] ⚠️  Found missing trade: {symbol} ticket #{ticket}")
                    
                    entry_price = getattr(entry_deal, 'price', 0)
                    exit_price = getattr(exit_deal, 'price', 0)
                    open_type = getattr(entry_deal, 'type', -1)
                    open_volume = getattr(entry_deal, 'volume', 0.01)
                    
                    # Calculate PnL
                    pnl = 0.0
                    try:
                        symbol_info = mt5.symbol_info(symbol)
                        if symbol_info:
                            tick_value = symbol_info.trade_tick_value
                            point = symbol_info.point
                            pip_multiplier = 1 / point if point > 0 else 10000
                            
                            if open_type == 0:  # BUY
                                pips = (exit_price - entry_price) * pip_multiplier
                            else:  # SELL
                                pips = (entry_price - exit_price) * pip_multiplier
                            
                            pnl = pips * open_volume * tick_value
                        else:
                            pnl = (exit_price - entry_price) * open_volume * 100000
                    except Exception as e:
                        logger.warning(f"[PERIODIC-SYNC] Could not calculate PnL: {e}")
                        pnl = (exit_price - entry_price) * open_volume * 100000
                    
                    # Convert timestamps
                    entry_timestamp = datetime.utcfromtimestamp(entry_deal.time_msc / 1000) if hasattr(entry_deal, 'time_msc') else datetime.utcfromtimestamp(entry_deal.time if hasattr(entry_deal, 'time') else now.timestamp())
                    exit_timestamp = datetime.utcfromtimestamp(exit_deal.time_msc / 1000) if hasattr(exit_deal, 'time_msc') else datetime.utcfromtimestamp(exit_deal.time if hasattr(exit_deal, 'time') else now.timestamp())
                    
                    # Determine close reason
                    exit_comment = getattr(exit_deal, 'comment', '').lower()
                    if 'tp' in exit_comment:
                        status = "tp_closed"
                    elif 'sl' in exit_comment:
                        status = "sl_closed"
                    else:
                        status = "closed"
                    
                    # Save to database
                    trade_data = {
                        'ticket': ticket,
                        'pair': symbol,
                        'direction': "BUY" if open_type == 0 else "SELL",
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'lot_size': open_volume,
                        'pnl': pnl,
                        'strategy': 'CONFLUENT',
                        'entry_time': entry_timestamp.isoformat() + "Z",
                        'exit_time': exit_timestamp.isoformat() + "Z",
                        'entry_hour': entry_timestamp.hour,
                        'day_of_week': entry_timestamp.strftime('%A'),
                    }
                    
                    try:
                        saved = db.save_trade(trade_data)
                        if saved:
                            logger.warning(f"[PERIODIC-SYNC] 🔧 Recovered missing trade: {symbol} {trade_data['direction']} #{ticket} PnL={pnl:.2f}")
                            recovered_count += 1
                    except Exception as e:
                        logger.error(f"[PERIODIC-SYNC] Failed to save recovered trade: {e}")
            
            if recovered_count > 0:
                logger.warning(f"[PERIODIC-SYNC] ⚠️  RECONCILIATION ALERT: {recovered_count} trades recovered during periodic sync")
            else:
                logger.info("[PERIODIC-SYNC] ✅ Periodic reconciliation: All trades accounted for")
            
            return recovered_count
            
        except Exception as e:
            logger.error(f"[PERIODIC-SYNC] Periodic reconciliation failed: {e}", exc_info=True)
            return 0
