"""
Signals Engine
Detects and validates trading signals
"""
from dataclasses import dataclass
from typing import Optional
from enum import Enum


class SignalType(Enum):
    """Types of trading signals"""
    BREAKOUT = "breakout"
    PULLBACK = "pullback"
    REVERSAL = "reversal"
    TREND_CONTINUATION = "trend_continuation"
    STRUCTURE_BREAK = "structure_break"
    EMA_CROSS = "ema_cross"
    SUPPORT_RESISTANCE = "support_resistance"


class SignalStrength(Enum):
    """Signal strength classification"""
    WEAK = 1          # < 40%
    MODERATE = 2      # 40-60%
    STRONG = 3        # 60-80%
    VERY_STRONG = 4   # > 80%


@dataclass
class Signal:
    """Trading signal with metadata"""
    signal_type: SignalType
    pair: str
    direction: str  # "BUY" or "SELL"
    entry_price: float
    strength: float  # 0-100
    confidence: float  # 0-100
    
    # Technical levels
    support_level: Optional[float] = None
    resistance_level: Optional[float] = None
    ema50: Optional[float] = None
    ema200: Optional[float] = None
    atr: Optional[float] = None
    
    # Strategy info
    strategy_name: str = ""
    notes: str = ""
    
    def get_strength_category(self) -> SignalStrength:
        """Classify signal strength"""
        if self.strength < 40:
            return SignalStrength.WEAK
        elif self.strength < 60:
            return SignalStrength.MODERATE
        elif self.strength < 80:
            return SignalStrength.STRONG
        else:
            return SignalStrength.VERY_STRONG
    
    def is_high_confidence(self, threshold: float = 60.0) -> bool:
        """Check if signal meets confidence threshold"""
        return self.confidence >= threshold


class SignalsEngine:
    """Generates and validates trading signals"""
    
    @staticmethod
    def detect_breakout(
        current_price: float,
        resistance: float,
        support: float,
        ema50: float,
        ema200: float,
        volume_ratio: float = 1.5,
        atr: float = 0.0
    ) -> Optional[Signal]:
        """
        Detect breakout signals
        Volume ratio: current volume / average volume
        """
        direction = None
        strength = 0
        confidence = 0
        
        # Upside breakout
        if current_price > resistance and ema50 > ema200:
            direction = "BUY"
            strength = min(100, 70 + (volume_ratio - 1) * 10)
            confidence = min(100, 50 + (current_price - resistance) / atr * 5) if atr > 0 else 60
        
        # Downside breakout
        elif current_price < support and ema50 < ema200:
            direction = "SELL"
            strength = min(100, 70 + (volume_ratio - 1) * 10)
            confidence = min(100, 50 + (support - current_price) / atr * 5) if atr > 0 else 60
        
        if direction is None:
            return None
        
        return Signal(
            signal_type=SignalType.BREAKOUT,
            pair="",  # Will be set by caller
            direction=direction,
            entry_price=current_price,
            strength=strength,
            confidence=confidence,
            support_level=support,
            resistance_level=resistance,
            ema50=ema50,
            ema200=ema200,
            atr=atr,
            strategy_name="Breakout + Volume"
        )
    
    @staticmethod
    def detect_pullback(
        current_price: float,
        resistance: float,
        support: float,
        ema50: float,
        ema200: float,
        pullback_percent: float = 0.5  # 50% retracement
    ) -> Optional[Signal]:
        """
        Detect pullback to support/resistance
        pullback_percent: how much of the move has been retraced (0-1)
        """
        direction = None
        strength = 0
        confidence = 0
        
        # Pullback to support (buy signal)
        if support < current_price < ema50 and ema50 > ema200:
            distance_from_support = current_price - support
            distance_to_resistance = resistance - support
            
            if distance_to_resistance > 0:
                retracement = distance_from_support / distance_to_resistance
                if 0.3 < retracement < 0.7:  # 30-70% retracement
                    direction = "BUY"
                    strength = 75 - abs(retracement - pullback_percent) * 50
                    confidence = 70
        
        # Pullback to resistance (sell signal)
        elif ema50 < current_price < resistance and ema50 < ema200:
            distance_from_resistance = resistance - current_price
            distance_from_support = current_price - support
            
            if distance_from_support > 0:
                retracement = distance_from_resistance / distance_from_support
                if 0.3 < retracement < 0.7:
                    direction = "SELL"
                    strength = 75 - abs(retracement - pullback_percent) * 50
                    confidence = 70
        
        if direction is None:
            return None
        
        return Signal(
            signal_type=SignalType.PULLBACK,
            pair="",
            direction=direction,
            entry_price=current_price,
            strength=strength,
            confidence=confidence,
            support_level=support,
            resistance_level=resistance,
            ema50=ema50,
            ema200=ema200,
            strategy_name="Pullback + EMA"
        )
    
    @staticmethod
    def detect_trend_continuation(
        current_price: float,
        ema50: float,
        ema200: float,
        trend_strength: float = 0.8
    ) -> Optional[Signal]:
        """
        Detect strong trend continuation
        trend_strength: how aligned the EMAs are (0-1)
        """
        direction = None
        strength = 0
        confidence = 0
        
        # Uptrend: price above EMA50, EMA50 above EMA200
        if current_price > ema50 > ema200:
            direction = "BUY"
            strength = min(100, 60 + trend_strength * 40)
            confidence = min(100, 50 + trend_strength * 50)
        
        # Downtrend: price below EMA50, EMA50 below EMA200
        elif current_price < ema50 < ema200:
            direction = "SELL"
            strength = min(100, 60 + trend_strength * 40)
            confidence = min(100, 50 + trend_strength * 50)
        
        if direction is None:
            return None
        
        return Signal(
            signal_type=SignalType.TREND_CONTINUATION,
            pair="",
            direction=direction,
            entry_price=current_price,
            strength=strength,
            confidence=confidence,
            ema50=ema50,
            ema200=ema200,
            strategy_name="Trend Continuation"
        )
    
    @staticmethod
    def calculate_rr_ratio(
        entry_price: float,
        stop_loss: float,
        take_profit: float,
        direction: str
    ) -> float:
        """Calculate Risk/Reward ratio"""
        if direction == "BUY":
            risk = entry_price - stop_loss
            reward = take_profit - entry_price
        else:  # SELL
            risk = stop_loss - entry_price
            reward = entry_price - take_profit
        
        if risk <= 0:
            return 0
        
        return reward / risk
