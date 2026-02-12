"""
Position Manager
Manages active positions, trailing stops, and break-even logic
"""
from typing import Optional, List, Dict
from datetime import datetime


class Position:
    """Active position object"""
    
    def __init__(self, ticket: str, pair: str, lot_size: float, entry_price: float,
                 stop_loss: float, take_profit: float, direction: str):
        self.ticket = ticket
        self.pair = pair
        self.lot_size = lot_size
        self.entry_price = entry_price
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.direction = direction
        self.current_price = entry_price
        self.entry_time = datetime.utcnow()
        
        self.trailing_stop_enabled = False
        self.trailing_stop_distance = 0
        self.trailing_stop_price = stop_loss
        
        self.breakeven_enabled = False
        self.breakeven_activated_at = None
        
        self.partial_closes = []
        self.remaining_lot_size = lot_size
        
    def update_price(self, new_price: float):
        """Update current price and check conditions"""
        self.current_price = new_price
        
        # Update trailing stop
        if self.trailing_stop_enabled:
            self._update_trailing_stop()
        
        # Check break-even activation
        if not self.breakeven_enabled:
            self._check_breakeven_activation()
    
    def _update_trailing_stop(self):
        """Update trailing stop based on new price"""
        if self.direction == "BUY":
            # For BUY, trailing stop follows price upward
            new_ts = self.current_price - self.trailing_stop_distance
            if new_ts > self.trailing_stop_price:
                self.trailing_stop_price = new_ts
        else:  # SELL
            # For SELL, trailing stop follows price downward
            new_ts = self.current_price + self.trailing_stop_distance
            if new_ts < self.trailing_stop_price:
                self.trailing_stop_price = new_ts
    
    def _check_breakeven_activation(self):
        """Check if break-even conditions are met"""
        # Check if break-even should be activated
        # This is typically when RR is 50-75% achieved
        if self.direction == "BUY":
            profit_achieved = self.current_price - self.entry_price
            total_potential = self.take_profit - self.entry_price
        else:
            profit_achieved = self.entry_price - self.current_price
            total_potential = self.entry_price - self.take_profit
        
        if total_potential > 0:
            percent_achieved = (profit_achieved / total_potential) * 100
            if percent_achieved >= 50 and not self.breakeven_enabled:
                self.activate_breakeven()
    
    def activate_breakeven(self):
        """Activate break-even stop"""
        self.breakeven_enabled = True
        self.breakeven_activated_at = datetime.utcnow()
        self.stop_loss = self.entry_price
    
    def activate_trailing_stop(self, distance: float):
        """Activate trailing stop"""
        self.trailing_stop_enabled = True
        self.trailing_stop_distance = distance
        self.trailing_stop_price = self.current_price - distance if self.direction == "BUY" else self.current_price + distance
    
    def record_partial_close(self, lot_size: float, price: float) -> bool:
        """Record partial close"""
        if lot_size > self.remaining_lot_size:
            return False
        
        self.partial_closes.append({
            "timestamp": datetime.utcnow(),
            "lot_size": lot_size,
            "price": price
        })
        self.remaining_lot_size -= lot_size
        return True
    
    def get_current_pnl(self) -> float:
        """Calculate current P&L"""
        if self.direction == "BUY":
            pnl = (self.current_price - self.entry_price) * self.remaining_lot_size * 100000
        else:
            pnl = (self.entry_price - self.current_price) * self.remaining_lot_size * 100000
        return pnl
    
    def get_current_pnl_percent(self) -> float:
        """Calculate current P&L percentage"""
        if self.direction == "BUY":
            change = (self.current_price - self.entry_price) / self.entry_price
        else:
            change = (self.entry_price - self.current_price) / self.entry_price
        return change * 100
    
    def is_at_stop_loss(self) -> bool:
        """Check if position hit stop loss"""
        if self.direction == "BUY":
            return self.current_price <= self.stop_loss
        else:
            return self.current_price >= self.stop_loss
    
    def is_at_take_profit(self) -> bool:
        """Check if position hit take profit"""
        if self.direction == "BUY":
            return self.current_price >= self.take_profit
        else:
            return self.current_price <= self.take_profit
    
    def is_at_trailing_stop(self) -> bool:
        """Check if position hit trailing stop"""
        if not self.trailing_stop_enabled:
            return False
        
        if self.direction == "BUY":
            return self.current_price <= self.trailing_stop_price
        else:
            return self.current_price >= self.trailing_stop_price
    
    def get_duration(self) -> float:
        """Get position duration in seconds"""
        return (datetime.utcnow() - self.entry_time).total_seconds()
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "ticket": self.ticket,
            "pair": self.pair,
            "direction": self.direction,
            "entry_price": self.entry_price,
            "current_price": self.current_price,
            "lot_size": self.lot_size,
            "remaining_lot_size": self.remaining_lot_size,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "pnl": self.get_current_pnl(),
            "pnl_percent": self.get_current_pnl_percent(),
            "entry_time": self.entry_time.isoformat(),
            "duration_seconds": self.get_duration(),
            "breakeven_enabled": self.breakeven_enabled,
            "trailing_stop_enabled": self.trailing_stop_enabled,
            "trailing_stop_price": self.trailing_stop_price,
            "partial_closes": self.partial_closes,
        }


class PositionManager:
    """Manages all active positions"""
    
    def __init__(self):
        self.positions: Dict[str, Position] = {}
    
    def open_position(self, ticket: str, pair: str, lot_size: float, entry_price: float,
                     stop_loss: float, take_profit: float, direction: str) -> Position:
        """Open new position"""
        position = Position(ticket, pair, lot_size, entry_price, stop_loss, take_profit, direction)
        self.positions[ticket] = position
        return position
    
    def get_position(self, ticket: str) -> Optional[Position]:
        """Get position by ticket"""
        return self.positions.get(ticket)
    
    def close_position(self, ticket: str) -> Optional[Position]:
        """Close position"""
        return self.positions.pop(ticket, None)
    
    def update_prices(self, prices: Dict[str, float]):
        """Update prices for all positions"""
        for ticket, position in self.positions.items():
            if ticket in prices:
                position.update_price(prices[ticket])
    
    def get_all_positions(self) -> List[Position]:
        """Get all open positions"""
        return list(self.positions.values())
    
    def get_positions_by_pair(self, pair: str) -> List[Position]:
        """Get positions for specific pair"""
        return [p for p in self.positions.values() if p.pair == pair]
    
    def count_open_positions(self) -> int:
        """Count open positions"""
        return len(self.positions)
    
    def get_total_exposure(self) -> float:
        """Get total position exposure in lots"""
        return sum(p.remaining_lot_size for p in self.positions.values())
    
    def get_total_pnl(self) -> float:
        """Get total P&L across all positions"""
        return sum(p.get_current_pnl() for p in self.positions.values())
    
    def get_at_risk_positions(self) -> List[Position]:
        """Get positions that hit stop loss"""
        return [p for p in self.positions.values() if p.is_at_stop_loss()]
    
    def get_at_target_positions(self) -> List[Position]:
        """Get positions that hit take profit"""
        return [p for p in self.positions.values() if p.is_at_take_profit()]
    
    def get_trailing_stop_hits(self) -> List[Position]:
        """Get positions that hit trailing stop"""
        return [p for p in self.positions.values() if p.is_at_trailing_stop()]
    
    def get_positions_dict(self) -> List[dict]:
        """Get all positions as dictionaries"""
        return [p.to_dict() for p in self.positions.values()]
