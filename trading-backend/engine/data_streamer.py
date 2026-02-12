"""
Real-Time Data Streamer
Pushes live updates via WebSocket
"""
import asyncio
from typing import Dict, List, Optional, Callable
from datetime import datetime
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class StreamUpdate:
    """Real-time update to stream"""
    update_type: str  # 'price', 'trade', 'portfolio', 'position'
    data: Dict
    timestamp: datetime
    account_id: str


class DataStreamer:
    """Manages real-time data streaming"""
    
    def __init__(self):
        self.subscribers: Dict[str, List[Callable]] = {}  # account_id -> [callbacks]
        self.last_prices: Dict[str, Dict] = {}  # symbol -> price data
        self.last_account_update: Dict[str, Dict] = {}  # account_id -> account data
        self.streaming = False
        
    def subscribe(self, account_id: str, callback: Callable):
        """Subscribe to updates for an account"""
        if account_id not in self.subscribers:
            self.subscribers[account_id] = []
        self.subscribers[account_id].append(callback)
        logger.info(f"New subscriber: {account_id}")
    
    def unsubscribe(self, account_id: str, callback: Callable):
        """Unsubscribe from updates"""
        if account_id in self.subscribers:
            self.subscribers[account_id].remove(callback)
            logger.info(f"Unsubscribed: {account_id}")
    
    async def broadcast_update(self, update: StreamUpdate):
        """Broadcast update to all subscribers for an account"""
        if update.account_id not in self.subscribers:
            return
        
        tasks = []
        for callback in self.subscribers[update.account_id]:
            try:
                if asyncio.iscoroutinefunction(callback):
                    tasks.append(callback(update))
                else:
                    callback(update)
            except Exception as e:
                logger.error(f"Callback error: {e}")
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    async def stream_prices(self, broker, symbols: List[str], account_id: str, 
                          interval: float = 0.5):
        """Stream price updates"""
        while self.streaming:
            try:
                prices = broker.get_prices(symbols)
                
                for symbol, price_data in prices.items():
                    # Check if price changed
                    if symbol in self.last_prices:
                        if self.last_prices[symbol]["bid"] != price_data["bid"]:
                            update = StreamUpdate(
                                update_type="price",
                                data={
                                    "symbol": symbol,
                                    "bid": price_data["bid"],
                                    "ask": price_data["ask"],
                                    "spread": price_data["spread"],
                                    "time": price_data["time"].isoformat()
                                },
                                timestamp=datetime.utcnow(),
                                account_id=account_id
                            )
                            await self.broadcast_update(update)
                    
                    self.last_prices[symbol] = price_data
                
                await asyncio.sleep(interval)
            except Exception as e:
                logger.error(f"Stream prices error: {e}")
                await asyncio.sleep(interval)
    
    async def stream_account(self, broker, account_id: str, interval: float = 1.0):
        """Stream account/portfolio updates"""
        while self.streaming:
            try:
                account_info = broker.get_account_info()
                
                if account_info:
                    # Check if account changed
                    if account_id in self.last_account_update:
                        last = self.last_account_update[account_id]
                        if (last.get("equity") != account_info.get("equity") or
                            last.get("balance") != account_info.get("balance")):
                            
                            update = StreamUpdate(
                                update_type="portfolio",
                                data=account_info,
                                timestamp=datetime.utcnow(),
                                account_id=account_id
                            )
                            await self.broadcast_update(update)
                    else:
                        update = StreamUpdate(
                            update_type="portfolio",
                            data=account_info,
                            timestamp=datetime.utcnow(),
                            account_id=account_id
                        )
                        await self.broadcast_update(update)
                    
                    self.last_account_update[account_id] = account_info
                
                await asyncio.sleep(interval)
            except Exception as e:
                logger.error(f"Stream account error: {e}")
                await asyncio.sleep(interval)
    
    async def stream_positions(self, broker, account_id: str, interval: float = 0.2):
        """Stream position updates (P&L, etc)"""
        last_positions = {}
        
        while self.streaming:
            try:
                positions = broker.get_positions()
                
                for pos in positions:
                    ticket = pos.get("ticket") or f"{pos.get('symbol')}-{pos.get('type')}"
                    
                    # Check if position data changed
                    if ticket in last_positions:
                        if (last_positions[ticket].get("pnl") != pos.get("pnl") or
                            last_positions[ticket].get("current_price") != pos.get("current_price")):
                            
                            update = StreamUpdate(
                                update_type="position",
                                data=pos,
                                timestamp=datetime.utcnow(),
                                account_id=account_id
                            )
                            await self.broadcast_update(update)
                    else:
                        # New position
                        update = StreamUpdate(
                            update_type="position",
                            data=pos,
                            timestamp=datetime.utcnow(),
                            account_id=account_id
                        )
                        await self.broadcast_update(update)
                    
                    last_positions[ticket] = pos
                
                # Detect closed positions
                current_tickets = {pos.get("ticket") or f"{pos.get('symbol')}-{pos.get('type')}" 
                                  for pos in positions}
                for old_ticket in list(last_positions.keys()):
                    if old_ticket not in current_tickets:
                        update = StreamUpdate(
                            update_type="position_closed",
                            data={"ticket": old_ticket},
                            timestamp=datetime.utcnow(),
                            account_id=account_id
                        )
                        await self.broadcast_update(update)
                        del last_positions[old_ticket]
                
                await asyncio.sleep(interval)
            except Exception as e:
                logger.error(f"Stream positions error: {e}")
                await asyncio.sleep(interval)
    
    async def start_streaming(self, broker, account_id: str, symbols: List[str]):
        """Start all streaming tasks"""
        self.streaming = True
        logger.info(f"Starting stream for {account_id}")
        
        tasks = [
            asyncio.create_task(self.stream_prices(broker, symbols, account_id, interval=0.5)),
            asyncio.create_task(self.stream_account(broker, account_id, interval=1.0)),
            asyncio.create_task(self.stream_positions(broker, account_id, interval=0.2))
        ]
        
        return tasks
    
    def stop_streaming(self):
        """Stop all streaming"""
        self.streaming = False
        logger.info("Streaming stopped")


# Global instance
data_streamer = DataStreamer()
