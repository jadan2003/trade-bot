"""
OANDA Broker Integration (REST API)
Alternative to MT5
"""
import requests
import json
from typing import Optional, Dict, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class OANDABroker:
    """OANDA API wrapper"""
    
    BASE_URL = "https://api-fxpractice.oanda.com"  # Demo account
    # For live: "https://api-fxtrade.oanda.com"
    
    def __init__(self, account_id: str, api_token: str):
        self.account_id = account_id
        self.api_token = api_token
        self.headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        }
        self.connected = False
    
    def connect(self) -> bool:
        """Test connection to OANDA"""
        try:
            response = requests.get(
                f"{self.BASE_URL}/v3/accounts/{self.account_id}",
                headers=self.headers,
                timeout=5
            )
            
            if response.status_code == 200:
                self.connected = True
                logger.info("[OK] Connected to OANDA")
                return True
            else:
                logger.error(f"OANDA connection failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"OANDA connection error: {e}")
            return False
    
    def get_account_info(self) -> Optional[Dict]:
        """Get account information"""
        if not self.connected:
            return None
        
        try:
            response = requests.get(
                f"{self.BASE_URL}/v3/accounts/{self.account_id}",
                headers=self.headers
            )
            
            if response.status_code != 200:
                return None
            
            data = response.json()["account"]
            return {
                "balance": float(data["balance"]),
                "equity": float(data["equity"]),
                "margin_used": float(data["marginUsed"]),
                "margin_available": float(data["marginAvailable"]),
                "margin_rate": float(data["marginRate"]),
                "unrealized_pl": float(data["unrealizedPL"]),
                "realized_pl": float(data["realizedPL"]),
                "currency": data["currency"]
            }
        except Exception as e:
            logger.error(f"Get account info error: {e}")
            return None
    
    def get_price(self, symbol: str) -> Optional[Dict]:
        """Get current price"""
        if not self.connected:
            return None
        
        try:
            response = requests.get(
                f"{self.BASE_URL}/v3/instruments/{symbol}/candles?count=1&granularity=M1",
                headers=self.headers
            )
            
            if response.status_code != 200:
                return None
            
            data = response.json()
            bid = float(data["candles"][0]["bid"]["c"]) if data["candles"] else 0
            ask = float(data["candles"][0]["ask"]["c"]) if data["candles"] else 0
            
            return {
                "symbol": symbol,
                "bid": bid,
                "ask": ask,
                "spread": (ask - bid) * 100000,  # in pips
                "time": datetime.utcnow()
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
                   stop_loss: float, take_profit: float) -> Optional[str]:
        """Place order and return order ID"""
        if not self.connected:
            return None
        
        try:
            request_body = {
                "order": {
                    "symbol": symbol,
                    "units": lot_size if direction == "BUY" else -lot_size,
                    "type": "MARKET",
                    "stopLossOnFill": {
                        "price": str(stop_loss)
                    },
                    "takeProfitOnFill": {
                        "price": str(take_profit)
                    }
                }
            }
            
            response = requests.post(
                f"{self.BASE_URL}/v3/accounts/{self.account_id}/orders",
                headers=self.headers,
                json=request_body
            )
            
            if response.status_code in [200, 201]:
                data = response.json()
                order_id = data["orderFillTransaction"]["id"]
                logger.info(f"[OK] Order placed: {order_id}")
                return order_id
            else:
                logger.error(f"Order failed: {response.text}")
                return None
        except Exception as e:
            logger.error(f"Place order error: {e}")
            return None
    
    def close_position(self, symbol: str, units: float) -> bool:
        """Close position"""
        if not self.connected:
            return False
        
        try:
            request_body = {
                "longUnits": "0" if units > 0 else "NONE",
                "shortUnits": "0" if units < 0 else "NONE"
            }
            
            response = requests.put(
                f"{self.BASE_URL}/v3/accounts/{self.account_id}/positions/{symbol}/close",
                headers=self.headers,
                json=request_body
            )
            
            return response.status_code in [200, 204]
        except Exception as e:
            logger.error(f"Close position error: {e}")
            return False
    
    def modify_position(self, symbol: str, stop_loss: float, take_profit: float) -> bool:
        """Modify position SL/TP via new orders"""
        if not self.connected:
            return False
        
        try:
            request_body = {
                "stopLossOnFill": {
                    "price": str(stop_loss)
                },
                "takeProfitOnFill": {
                    "price": str(take_profit)
                }
            }
            
            response = requests.put(
                f"{self.BASE_URL}/v3/accounts/{self.account_id}/positions/{symbol}/clientExtensions",
                headers=self.headers,
                json=request_body
            )
            
            return response.status_code in [200, 204]
        except Exception as e:
            logger.error(f"Modify position error: {e}")
            return False
    
    def get_positions(self) -> List[Dict]:
        """Get all open positions"""
        if not self.connected:
            return []
        
        try:
            response = requests.get(
                f"{self.BASE_URL}/v3/accounts/{self.account_id}/positions",
                headers=self.headers
            )
            
            if response.status_code != 200:
                return []
            
            data = response.json()
            result = []
            
            for pos in data.get("positions", []):
                if pos["long"]["units"] != "0" or pos["short"]["units"] != "0":
                    units = float(pos["long"]["units"]) or float(pos["short"]["units"])
                    result.append({
                        "symbol": pos["instrument"],
                        "units": units,
                        "pl": float(pos["unrealizedPL"]),
                        "pl_percent": (float(pos["unrealizedPL"]) / float(pos["marginRequired"])) * 100 if pos["marginRequired"] else 0
                    })
            
            return result
        except Exception as e:
            logger.error(f"Get positions error: {e}")
            return []
    
    def get_margin_info(self) -> Optional[Dict]:
        """Get margin information"""
        info = self.get_account_info()
        if not info:
            return None
        
        return {
            "margin_used": info["margin_used"],
            "margin_available": info["margin_available"],
            "margin_rate": info["margin_rate"],
            "margin_percentage": (info["margin_used"] / (info["margin_used"] + info["margin_available"]) * 100) if (info["margin_used"] + info["margin_available"]) > 0 else 0
        }
