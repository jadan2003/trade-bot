"""
Volatility Filter
Manages volatility-based trading restrictions
"""
from typing import Optional


class VolatilityFilter:
    """Filters trades based on volatility levels"""
    
    @staticmethod
    def classify_volatility(atr: float, atr_baseline: float) -> str:
        """
        Classify volatility level
        atr_baseline: normal volatility reference point
        """
        if atr < atr_baseline * 0.5:
            return "very_low"
        elif atr < atr_baseline * 0.8:
            return "low"
        elif atr < atr_baseline * 1.2:
            return "normal"
        elif atr < atr_baseline * 1.5:
            return "high"
        else:
            return "very_high"
    
    @staticmethod
    def is_high_volatility(atr: float, atr_baseline: float, threshold: float = 1.5) -> bool:
        """Check if volatility exceeds threshold"""
        return atr > atr_baseline * threshold
    
    @staticmethod
    def should_skip_trade(atr: float, max_volatility_atr: Optional[float], 
                         skip_high_volatility: bool) -> bool:
        """Check if trade should be skipped due to volatility"""
        if not skip_high_volatility or max_volatility_atr is None:
            return False
        return atr > max_volatility_atr
    
    @staticmethod
    def adjust_position_size(atr: float, atr_baseline: float, base_size: float) -> float:
        """
        Adjust position size based on volatility
        Higher volatility = smaller position
        """
        volatility_ratio = atr / atr_baseline
        
        # Scale position size inversely to volatility
        if volatility_ratio < 0.5:
            return base_size * 1.2  # Very low vol, increase size
        elif volatility_ratio < 0.8:
            return base_size * 1.1
        elif volatility_ratio < 1.2:
            return base_size  # Normal
        elif volatility_ratio < 1.5:
            return base_size * 0.9
        elif volatility_ratio < 2.0:
            return base_size * 0.7
        else:
            return base_size * 0.5  # Very high vol, reduce significantly
    
    @staticmethod
    def adjust_stop_loss(atr: float, atr_baseline: float, base_stop_pips: float) -> float:
        """
        Adjust stop loss distance based on volatility
        Higher volatility = wider stops
        """
        volatility_ratio = atr / atr_baseline
        return base_stop_pips * max(0.8, min(volatility_ratio, 1.5))
    
    @staticmethod
    def get_volatility_score(atr: float, rsi: Optional[float] = None, 
                            bb_width: Optional[float] = None) -> float:
        """
        Calculate composite volatility score (0-100)
        Combines multiple indicators
        """
        score = 0
        weight = 0
        
        # ATR component (default weight: 0.6)
        if atr is not None:
            atr_normalized = min(atr / 100, 1.0)  # Normalize assuming max ATR ~100
            score += atr_normalized * 60
            weight += 60
        
        # RSI component (high RSI or low RSI = volatility)
        if rsi is not None:
            rsi_volatility = abs(rsi - 50) / 50  # 0 at 50, 1 at 0 or 100
            score += rsi_volatility * 20
            weight += 20
        
        # Bollinger Bands width component
        if bb_width is not None:
            bb_normalized = min(bb_width / 200, 1.0)  # Normalize
            score += bb_normalized * 20
            weight += 20
        
        if weight == 0:
            return 0
        
        return (score / weight) * 100
