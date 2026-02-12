"""
Execution Manager
Handles order placement, fills, and execution logic
"""
from typing import Optional, List
from datetime import datetime
from enum import Enum


class OrderStatus(Enum):
    PENDING = "pending"
    SENT = "sent"
    PARTIAL_FILLED = "partial_filled"
    FILLED = "filled"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class Order:
    """Order object"""
    
    def __init__(self, ticket: str, pair: str, lot_size: float, price: float,
                 order_type: str, direction: str):
        self.ticket = ticket
        self.pair = pair
        self.lot_size = lot_size
        self.price = price
        self.order_type = order_type  # Market, Limit, Stop
        self.direction = direction  # BUY, SELL
        self.status = OrderStatus.PENDING
        self.created_at = datetime.utcnow()
        self.filled_at = None
        self.filled_price = None
        self.filled_volume = 0.0
        self.slippage = 0.0
        self.rejection_reason = None
    
    def mark_sent(self):
        """Mark order as sent"""
        self.status = OrderStatus.SENT
    
    def fill_order(self, filled_price: float, filled_volume: float = None, slippage: float = 0.0):
        """Fill order"""
        if filled_volume is None:
            filled_volume = self.lot_size
        
        self.filled_volume = filled_volume
        self.filled_price = filled_price
        self.slippage = slippage
        self.filled_at = datetime.utcnow()
        
        if filled_volume >= self.lot_size:
            self.status = OrderStatus.FILLED
        else:
            self.status = OrderStatus.PARTIAL_FILLED
    
    def reject_order(self, reason: str):
        """Reject order"""
        self.status = OrderStatus.REJECTED
        self.rejection_reason = reason
    
    def cancel_order(self):
        """Cancel order"""
        self.status = OrderStatus.CANCELLED
    
    def to_dict(self):
        return {
            "ticket": self.ticket,
            "pair": self.pair,
            "lot_size": self.lot_size,
            "price": self.price,
            "order_type": self.order_type,
            "direction": self.direction,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "filled_at": self.filled_at.isoformat() if self.filled_at else None,
            "filled_price": self.filled_price,
            "filled_volume": self.filled_volume,
            "slippage": self.slippage,
            "rejection_reason": self.rejection_reason
        }


class ExecutionManager:
    """Manages order execution"""
    
    def __init__(self):
        self.orders: dict = {}
        self.order_history: list = []
        self.execution_stats = {
            "total_orders": 0,
            "filled_orders": 0,
            "rejected_orders": 0,
            "average_slippage": 0.0,
            "total_slippage": 0.0
        }
    
    def create_order(self, ticket: str, pair: str, lot_size: float, price: float,
                    order_type: str, direction: str) -> Order:
        """Create new order"""
        order = Order(ticket, pair, lot_size, price, order_type, direction)
        self.orders[ticket] = order
        self.execution_stats["total_orders"] += 1
        return order
    
    def send_order(self, ticket: str) -> bool:
        """Send order to broker"""
        if ticket not in self.orders:
            return False
        
        order = self.orders[ticket]
        order.mark_sent()
        return True
    
    def fill_order(self, ticket: str, filled_price: float, filled_volume: float = None,
                  slippage: float = 0.0) -> bool:
        """Fill order"""
        if ticket not in self.orders:
            return False
        
        order = self.orders[ticket]
        order.fill_order(filled_price, filled_volume, slippage)
        
        # Update stats
        self.execution_stats["filled_orders"] += 1
        self.execution_stats["total_slippage"] += slippage
        
        if self.execution_stats["filled_orders"] > 0:
            self.execution_stats["average_slippage"] = (
                self.execution_stats["total_slippage"] / self.execution_stats["filled_orders"]
            )
        
        # Archive order
        self.order_history.append(order.to_dict())
        del self.orders[ticket]
        
        return True
    
    def reject_order(self, ticket: str, reason: str) -> bool:
        """Reject order"""
        if ticket not in self.orders:
            return False
        
        order = self.orders[ticket]
        order.reject_order(reason)
        self.execution_stats["rejected_orders"] += 1
        
        # Archive order
        self.order_history.append(order.to_dict())
        del self.orders[ticket]
        
        return True
    
    def cancel_order(self, ticket: str) -> bool:
        """Cancel order"""
        if ticket not in self.orders:
            return False
        
        order = self.orders[ticket]
        order.cancel_order()
        
        # Archive order
        self.order_history.append(order.to_dict())
        del self.orders[ticket]
        
        return True
    
    def get_pending_orders(self) -> List[Order]:
        """Get all pending orders"""
        return [o for o in self.orders.values() if o.status in [OrderStatus.PENDING, OrderStatus.SENT]]
    
    def get_order(self, ticket: str) -> Optional[Order]:
        """Get order by ticket"""
        return self.orders.get(ticket)
    
    def get_execution_stats(self) -> dict:
        """Get execution statistics"""
        return self.execution_stats.copy()
    
    def get_order_history(self) -> List[dict]:
        """Get order history"""
        return self.order_history.copy()
