"""
Trade State Machine
Manages complete trade lifecycle: Pending → Filled → Active → Closed
"""
from enum import Enum
from datetime import datetime
from typing import Optional, Dict, Any
from dataclasses import dataclass


class TradeState(Enum):
    """Trade lifecycle states"""
    PENDING = "pending"              # Awaiting execution
    FILLED = "filled"                # Order filled
    ACTIVE = "active"                # Position open, monitoring
    PARTIAL_CLOSE = "partial_close"  # Partially closed
    CLOSED = "closed"                # Position fully closed
    CANCELLED = "cancelled"          # Order cancelled
    FAILED = "failed"                # Execution failed
    BREAKEVEN_SET = "breakeven_set"  # Break-even stop activated
    TRAILING_ACTIVATED = "trailing"  # Trailing stop active


@dataclass
class TradeStateEvent:
    """Represents a state transition event"""
    old_state: TradeState
    new_state: TradeState
    timestamp: datetime
    reason: str
    metadata: Dict[str, Any]


class TradeStateMachine:
    """State machine for trade lifecycle management"""
    
    def __init__(self, trade_id: str):
        self.trade_id = trade_id
        self.current_state = TradeState.PENDING
        self.state_history = []
        self.breakeven_activated = False
        self.trailing_activated = False
        self.partial_closes = []
        
    def transition(self, new_state: TradeState, reason: str, metadata: Optional[Dict] = None) -> bool:
        """Attempt state transition"""
        if not self._is_valid_transition(self.current_state, new_state):
            return False
        
        event = TradeStateEvent(
            old_state=self.current_state,
            new_state=new_state,
            timestamp=datetime.utcnow(),
            reason=reason,
            metadata=metadata or {}
        )
        
        self.state_history.append(event)
        self.current_state = new_state
        return True
    
    def _is_valid_transition(self, current: TradeState, next_state: TradeState) -> bool:
        """Validate state transition"""
        # Define valid transitions
        valid_transitions = {
            TradeState.PENDING: [TradeState.FILLED, TradeState.CANCELLED, TradeState.FAILED],
            TradeState.FILLED: [TradeState.ACTIVE, TradeState.CANCELLED],
            TradeState.ACTIVE: [
                TradeState.PARTIAL_CLOSE,
                TradeState.CLOSED,
                TradeState.BREAKEVEN_SET,
                TradeState.TRAILING_ACTIVATED,
                TradeState.FAILED
            ],
            TradeState.BREAKEVEN_SET: [
                TradeState.PARTIAL_CLOSE,
                TradeState.CLOSED,
                TradeState.TRAILING_ACTIVATED
            ],
            TradeState.TRAILING_ACTIVATED: [
                TradeState.PARTIAL_CLOSE,
                TradeState.CLOSED,
                TradeState.FAILED
            ],
            TradeState.PARTIAL_CLOSE: [
                TradeState.PARTIAL_CLOSE,
                TradeState.CLOSED,
                TradeState.BREAKEVEN_SET,
                TradeState.TRAILING_ACTIVATED
            ],
            TradeState.CLOSED: [],
            TradeState.CANCELLED: [],
            TradeState.FAILED: []
        }
        
        return next_state in valid_transitions.get(current, [])
    
    def activate_breakeven(self, price: float) -> bool:
        """Activate break-even stop"""
        if self.current_state not in [TradeState.ACTIVE, TradeState.PARTIAL_CLOSE]:
            return False
        
        self.breakeven_activated = True
        return self.transition(
            TradeState.BREAKEVEN_SET,
            "Break-even stop activated",
            {"breakeven_price": price}
        )
    
    def activate_trailing_stop(self, distance: float) -> bool:
        """Activate trailing stop"""
        allowed_states = [
            TradeState.ACTIVE,
            TradeState.PARTIAL_CLOSE,
            TradeState.BREAKEVEN_SET
        ]
        
        if self.current_state not in allowed_states:
            return False
        
        self.trailing_activated = True
        return self.transition(
            TradeState.TRAILING_ACTIVATED,
            "Trailing stop activated",
            {"trailing_distance": distance}
        )
    
    def record_partial_close(self, lot_size_closed: float, price: float) -> bool:
        """Record partial position close"""
        if self.current_state not in [
            TradeState.ACTIVE,
            TradeState.PARTIAL_CLOSE,
            TradeState.BREAKEVEN_SET,
            TradeState.TRAILING_ACTIVATED
        ]:
            return False
        
        close_event = {
            "timestamp": datetime.utcnow(),
            "lot_size": lot_size_closed,
            "price": price
        }
        self.partial_closes.append(close_event)
        
        return self.transition(
            TradeState.PARTIAL_CLOSE,
            "Partial close executed",
            close_event
        )
    
    def close_position(self, price: float, reason: str) -> bool:
        """Close remaining position"""
        allowed_states = [
            TradeState.ACTIVE,
            TradeState.PARTIAL_CLOSE,
            TradeState.BREAKEVEN_SET,
            TradeState.TRAILING_ACTIVATED
        ]
        
        if self.current_state not in allowed_states:
            return False
        
        return self.transition(
            TradeState.CLOSED,
            f"Position closed: {reason}",
            {"exit_price": price, "close_reason": reason}
        )
    
    def cancel_trade(self, reason: str) -> bool:
        """Cancel pending trade"""
        if self.current_state != TradeState.PENDING:
            return False
        
        return self.transition(
            TradeState.CANCELLED,
            f"Trade cancelled: {reason}",
            {}
        )
    
    def mark_failed(self, reason: str) -> bool:
        """Mark trade as failed"""
        if self.current_state in [TradeState.CLOSED, TradeState.CANCELLED]:
            return False
        
        return self.transition(
            TradeState.FAILED,
            f"Trade failed: {reason}",
            {}
        )
    
    def get_state_duration(self, state: TradeState) -> Optional[float]:
        """Get duration in current state (seconds)"""
        if self.current_state != state:
            return None
        
        # Find when we entered this state
        for event in reversed(self.state_history):
            if event.new_state == state:
                return (datetime.utcnow() - event.timestamp).total_seconds()
        
        return None
    
    def get_state_history_summary(self) -> list:
        """Get formatted state history"""
        return [
            {
                "from": event.old_state.value,
                "to": event.new_state.value,
                "timestamp": event.timestamp.isoformat(),
                "reason": event.reason,
                "metadata": event.metadata
            }
            for event in self.state_history
        ]
    
    def is_open(self) -> bool:
        """Check if trade is still open"""
        return self.current_state in [
            TradeState.ACTIVE,
            TradeState.PARTIAL_CLOSE,
            TradeState.BREAKEVEN_SET,
            TradeState.TRAILING_ACTIVATED
        ]
    
    def is_closed(self) -> bool:
        """Check if trade is closed"""
        return self.current_state in [
            TradeState.CLOSED,
            TradeState.CANCELLED,
            TradeState.FAILED
        ]
