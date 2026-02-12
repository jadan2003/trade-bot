"""
MT5 Broker Integration
Live price feeds, account management, order execution
"""
import MetaTrader5 as mt5
from typing import Optional, Dict, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class MT5Broker:
    """MetaTrader5 API wrapper"""
    
    def __init__(self, login: int, password: str, server: str):
        self.login = login
        self.password = password
        self.server = server
        self.connected = False
        
    def connect(self) -> bool:
        """Connect to MT5 terminal"""
        try:
            if not mt5.initialize(login=self.login, password=self.password, server=self.server):
                logger.error(f"MT5 initialization failed: {mt5.last_error()}")
                return False
            
            self.connected = True
            logger.info("✅ Connected to MT5")
            return True
        except Exception as e:
            logger.error(f"MT5 connection error: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from MT5"""
        if self.connected:
            mt5.shutdown()
            self.connected = False
            logger.info("Disconnected from MT5")
    
    def get_account_info(self) -> Optional[Dict]:
        """Get account information"""
        if not self.connected:
            return None
        
        try:
            info = mt5.account_info()
            return {
                "balance": info.balance,
                "equity": info.equity,
                "margin": info.margin,
                "margin_free": info.margin_free,
                "margin_level": info.margin_level,
                "profit": info.profit,
                "currency": info.currency
            }
        except Exception as e:
            logger.error(f"Get account info error: {e}")
            return None
    
    def get_price(self, symbol: str) -> Optional[Dict]:
        """Get current price for symbol"""
        if not self.connected:
            return None
        
        try:
            tick = mt5.symbol_info_tick(symbol)
            if tick is None:
                return None
            
            return {
                "symbol": symbol,
                "bid": tick.bid,
                "ask": tick.ask,
                "spread": (tick.ask - tick.bid) * 100000,  # in pips
                "time": datetime.fromtimestamp(tick.time),
                "volume": tick.volume
            }
        except Exception as e:
            logger.error(f"Get price error: {e}")
            return None
    
    def get_prices(self, symbols: List[str]) -> Dict:
        """Get prices for multiple symbols"""
        prices = {}
        for symbol in symbols:
            price = self.get_price(symbol)
            if price:
                prices[symbol] = price
        return prices
    
    def place_order(self, symbol: str, lot_size: float, direction: str, 
                   stop_loss: float, take_profit: float) -> Optional[int]:
        """Place order and return ticket number"""
        if not self.connected:
            return None
        
        try:
            order_type = mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": lot_size,
                "type": order_type,
                "price": mt5.symbol_info_tick(symbol).ask if direction == "BUY" else mt5.symbol_info_tick(symbol).bid,
                "sl": stop_loss,
                "tp": take_profit,
                "deviation": 20,
                "magic": 234000,
                "comment": "JIBU FX Trade",
            }
            
            result = mt5.order_send(request)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Order failed: {result.comment}")
                return None
            
            logger.info(f"✅ Order placed: {result.order}")
            return result.order
        except Exception as e:
            logger.error(f"Place order error: {e}")
            return None
    
    def close_position(self, ticket: int, symbol: str) -> bool:
        """Close position by ticket"""
        if not self.connected:
            return False
        
        try:
            position = mt5.positions_get(ticket=ticket)
            if not position:
                return False
            
            pos = position[0]
            order_type = mt5.ORDER_TYPE_SELL if pos.type == 0 else mt5.ORDER_TYPE_BUY
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": pos.volume,
                "type": order_type,
                "price": mt5.symbol_info_tick(symbol).ask if order_type == mt5.ORDER_TYPE_BUY else mt5.symbol_info_tick(symbol).bid,
                "deviation": 20,
                "magic": 234000,
                "comment": "JIBU FX Close",
            }
            
            result = mt5.order_send(request)
            return result.retcode == mt5.TRADE_RETCODE_DONE
        except Exception as e:
            logger.error(f"Close position error: {e}")
            return False
    
    def modify_position(self, ticket: int, stop_loss: float, take_profit: float) -> bool:
        """Modify position SL/TP"""
        if not self.connected:
            return False
        
        try:
            request = {
                "action": mt5.TRADE_ACTION_SLTP,
                "position": ticket,
                "sl": stop_loss,
                "tp": take_profit,
                "magic": 234000,
            }
            
            result = mt5.order_send(request)
            return result.retcode == mt5.TRADE_RETCODE_DONE
        except Exception as e:
            logger.error(f"Modify position error: {e}")
            return False
    
    def get_positions(self) -> List[Dict]:
        """Get all open positions"""
        if not self.connected:
            return []
        
        try:
            positions = mt5.positions_get()
            result = []
            for pos in positions:
                result.append({
                    "ticket": pos.ticket,
                    "symbol": pos.symbol,
                    "type": "BUY" if pos.type == 0 else "SELL",
                    "volume": pos.volume,
                    "open_price": pos.price_open,
                    "current_price": pos.price_current,
                    "sl": pos.sl,
                    "tp": pos.tp,
                    "pnl": pos.profit,
                    "pnl_percent": (pos.profit / (pos.price_open * pos.volume * 100000)) * 100 if pos.price_open > 0 else 0,
                    "open_time": datetime.fromtimestamp(pos.time),
                })
            return result
        except Exception as e:
            logger.error(f"Get positions error: {e}")
            return []
    
    def get_margin_info(self) -> Optional[Dict]:
        """Get margin information"""
        if not self.connected:
            return None
        
        try:
            info = mt5.account_info()
            return {
                "margin": info.margin,
                "margin_free": info.margin_free,
                "margin_level": info.margin_level,
                "margin_percentage": (info.margin / info.equity * 100) if info.equity > 0 else 0
            }
        except Exception as e:
            logger.error(f"Get margin info error: {e}")
            return None
