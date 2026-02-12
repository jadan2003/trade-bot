"""
Strategy Intelligence Engine
Multi-Timeframe Analysis, Market Regime Detection, Confluence Scoring
"""
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import math


class MarketRegime(str, Enum):
    """Market regime classification"""
    TRENDING_UP = "trending_up"
    TRENDING_DOWN = "trending_down"
    RANGING = "ranging"
    VOLATILE = "volatile"
    BREAKOUT = "breakout"


class SignalType(str, Enum):
    """Signal types"""
    BUY = "buy"
    SELL = "sell"
    NEUTRAL = "neutral"


class ConfluenceFactor(str, Enum):
    """Confluence scoring factors"""
    TREND_ALIGNMENT = "trend_alignment"
    STRUCTURE_BREAK = "structure_break"
    VOLATILITY_CONDITION = "volatility_condition"
    VOLUME_SPIKE = "volume_spike"
    SESSION_ALIGNMENT = "session_alignment"


@dataclass
class TimeframeData:
    """Price data for a single timeframe"""
    symbol: str
    timeframe: str  # H1, M5, M15, etc.
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    ema20: float
    ema50: float
    ema200: float
    atr: float
    rsi: float
    macd: float
    bollinger_upper: float
    bollinger_middle: float
    bollinger_lower: float


@dataclass
class ConfluenceScore:
    """Confluence scoring breakdown"""
    trend_alignment_score: float  # 0-20
    structure_break_score: float  # 0-20
    volatility_condition_score: float  # 0-20
    volume_spike_score: float  # 0-20
    session_alignment_score: float  # 0-20
    total_score: float  # 0-100
    recommendation: str  # "STRONG BUY", "BUY", "NEUTRAL", "SELL", "STRONG SELL"
    confidence: float  # 0-100


@dataclass
class StrategySignal:
    """Complete strategy signal with all factors"""
    symbol: str
    signal_type: SignalType
    market_regime: MarketRegime
    confluence_score: ConfluenceScore
    h1_trend: str  # "UP", "DOWN", "NEUTRAL"
    m5_signal: str  # "UP", "DOWN", "NEUTRAL"
    entry_price: float
    stop_loss: float
    take_profit: float
    risk_reward_ratio: float
    timestamp: datetime
    expiry_time: Optional[datetime]
    strategy_name: str


class MarketRegimeDetector:
    """Detects market regime (trending, ranging, volatile, breakout)"""
    
    @staticmethod
    def detect_regime(h1_data: TimeframeData, m5_data: TimeframeData) -> MarketRegime:
        """Detect market regime based on H1 and M5 data"""
        
        # Calculate volatility (ATR ratio)
        atr_ratio = h1_data.atr / h1_data.close if h1_data.close > 0 else 0
        
        # Check EMA positioning (trend strength)
        h1_ema_distance = abs(h1_data.ema50 - h1_data.ema200) / h1_data.close if h1_data.close > 0 else 0
        
        # High volatility
        if atr_ratio > 0.025:  # >2.5% ATR
            return MarketRegime.VOLATILE
        
        # Trending detection
        if h1_data.ema20 > h1_data.ema50 > h1_data.ema200:
            # Strong uptrend
            if h1_ema_distance > 0.005:  # EMAs well separated
                return MarketRegime.TRENDING_UP
        elif h1_data.ema20 < h1_data.ema50 < h1_data.ema200:
            # Strong downtrend
            if h1_ema_distance > 0.005:
                return MarketRegime.TRENDING_DOWN
        
        # Check for breakout (close near bollinger bands)
        bb_range = h1_data.bollinger_upper - h1_data.bollinger_lower
        close_to_upper = h1_data.bollinger_upper - h1_data.close
        close_to_lower = h1_data.close - h1_data.bollinger_lower
        
        if close_to_upper < bb_range * 0.1 or close_to_lower < bb_range * 0.1:
            return MarketRegime.BREAKOUT
        
        # Ranging (default if no clear trend)
        return MarketRegime.RANGING
    
    @staticmethod
    def get_regime_bias(regime: MarketRegime) -> str:
        """Get trading bias for regime"""
        if regime == MarketRegime.TRENDING_UP:
            return "UP"
        elif regime == MarketRegime.TRENDING_DOWN:
            return "DOWN"
        elif regime == MarketRegime.RANGING:
            return "NEUTRAL"
        elif regime == MarketRegime.VOLATILE:
            return "CAUTION"
        else:
            return "NEUTRAL"


class MultiTimeframeAnalyzer:
    """Analyzes price action across multiple timeframes"""
    
    @staticmethod
    def get_h1_trend(h1_data: TimeframeData) -> str:
        """Get H1 trend direction for confirmation"""
        
        # EMA alignment
        if h1_data.ema20 > h1_data.ema50 > h1_data.ema200:
            ema_trend = "UP"
        elif h1_data.ema20 < h1_data.ema50 < h1_data.ema200:
            ema_trend = "DOWN"
        else:
            ema_trend = "NEUTRAL"
        
        # RSI confirmation
        if h1_data.rsi > 60:
            rsi_bias = "UP"
        elif h1_data.rsi < 40:
            rsi_bias = "DOWN"
        else:
            rsi_bias = "NEUTRAL"
        
        # If EMA and RSI align, strong signal
        if ema_trend == rsi_bias and ema_trend != "NEUTRAL":
            return ema_trend
        
        # Default to EMA trend
        return ema_trend
    
    @staticmethod
    def get_m5_entry_signal(m5_data: TimeframeData, h1_trend: str) -> str:
        """Get M5 entry signal (must align with H1 trend)"""
        
        # M5 price action signal
        m5_above_ema = m5_data.close > m5_data.ema20
        m5_ema_uptrend = m5_data.ema20 > m5_data.ema50
        
        # Pullback entry detection (close near lower band or support)
        bb_range = m5_data.bollinger_upper - m5_data.bollinger_lower
        close_to_lower = m5_data.bollinger_lower + bb_range * 0.2
        
        # M5 signal
        if m5_above_ema and m5_ema_uptrend and m5_data.rsi > 40:
            m5_signal = "UP"
        elif m5_data.close < m5_data.ema20 and not m5_ema_uptrend and m5_data.rsi < 60:
            m5_signal = "DOWN"
        else:
            m5_signal = "NEUTRAL"
        
        # Filter by H1 trend
        if h1_trend == "UP" and m5_signal == "UP":
            return "UP"
        elif h1_trend == "DOWN" and m5_signal == "DOWN":
            return "DOWN"
        else:
            return "NEUTRAL"
    
    @staticmethod
    def get_structure_levels(m5_data: TimeframeData) -> Tuple[float, float]:
        """Identify key structure levels for entry/exit"""
        # Bollinger bands as structure
        return m5_data.bollinger_upper, m5_data.bollinger_lower


class ConfluenceScorer:
    """Calculates confluence score (0-100) based on multiple factors"""
    
    @staticmethod
    def score_trend_alignment(h1_trend: str, m5_signal: str, regime: MarketRegime) -> float:
        """Score trend alignment (0-20 points)"""
        score = 0.0
        
        # Perfect alignment
        if h1_trend == m5_signal and h1_trend != "NEUTRAL":
            score += 15.0
        elif h1_trend == m5_signal:
            score += 8.0
        elif h1_trend != "NEUTRAL" and m5_signal != "NEUTRAL":
            score += 3.0  # Both have signals, but different
        
        # Regime bonus
        if regime == MarketRegime.TRENDING_UP and h1_trend == "UP":
            score += 5.0
        elif regime == MarketRegime.TRENDING_DOWN and h1_trend == "DOWN":
            score += 5.0
        elif regime == MarketRegime.BREAKOUT:
            score += 3.0
        
        return min(score, 20.0)
    
    @staticmethod
    def score_structure_break(m5_data: TimeframeData, signal_type: str) -> float:
        """Score structure break (0-20 points)"""
        score = 0.0
        
        # Check if price broke structure (bollinger bands)
        bb_range = m5_data.bollinger_upper - m5_data.bollinger_lower
        
        if signal_type == "UP":
            # Check if below lower band + confirmed above middle
            distance_from_lower = m5_data.close - m5_data.bollinger_lower
            if distance_from_lower > 0 and distance_from_lower < bb_range * 0.3:
                score += 18.0  # Strong structure break from support
            elif distance_from_lower > bb_range * 0.3 and distance_from_lower < bb_range * 0.7:
                score += 10.0  # Mid-range setup
            else:
                score += 5.0
        
        elif signal_type == "DOWN":
            # Check if above upper band + confirmed below middle
            distance_from_upper = m5_data.bollinger_upper - m5_data.close
            if distance_from_upper > 0 and distance_from_upper < bb_range * 0.3:
                score += 18.0  # Strong structure break from resistance
            elif distance_from_upper > bb_range * 0.3 and distance_from_upper < bb_range * 0.7:
                score += 10.0
            else:
                score += 5.0
        
        return min(score, 20.0)
    
    @staticmethod
    def score_volatility_condition(m5_data: TimeframeData, h1_data: TimeframeData, regime: MarketRegime) -> float:
        """Score volatility condition (0-20 points)"""
        score = 0.0
        
        # ATR analysis
        atr_ratio = h1_data.atr / h1_data.close if h1_data.close > 0 else 0
        
        if regime == MarketRegime.TRENDING_UP or regime == MarketRegime.TRENDING_DOWN:
            # Trending regime - moderate volatility is good
            if 0.01 < atr_ratio < 0.025:
                score += 18.0
            elif atr_ratio < 0.01:
                score += 10.0  # Too quiet
            elif atr_ratio > 0.04:
                score += 8.0   # Too volatile
        
        elif regime == MarketRegime.RANGING:
            # Ranging regime - lower volatility is good
            if atr_ratio < 0.015:
                score += 15.0
            elif atr_ratio < 0.025:
                score += 10.0
            else:
                score += 5.0
        
        # RSI extremes
        if m5_data.rsi > 70 or m5_data.rsi < 30:
            score += 5.0  # Extreme readings = potential reversal
        
        return min(score, 20.0)
    
    @staticmethod
    def score_volume_spike(m5_data: TimeframeData, average_volume: float = 1000000) -> float:
        """Score volume spike (0-20 points)"""
        score = 0.0
        
        volume_ratio = m5_data.volume / average_volume if average_volume > 0 else 1.0
        
        if volume_ratio > 1.5:
            score += 18.0  # Strong volume spike
        elif volume_ratio > 1.2:
            score += 12.0  # Moderate volume
        elif volume_ratio > 0.8:
            score += 6.0   # Normal volume
        else:
            score += 2.0   # Low volume - caution
        
        return min(score, 20.0)
    
    @staticmethod
    def score_session_alignment(entry_hour: int, signal_type: str) -> float:
        """Score session alignment (0-20 points)"""
        score = 0.0
        
        # London session (8-17 UTC)
        london_session = 8 <= entry_hour < 17
        
        # NY session (13-22 UTC)
        ny_session = 13 <= entry_hour < 22
        
        # Asian session (0-8 UTC)
        asian_session = entry_hour < 8 or entry_hour >= 22
        
        # Major sessions get bonus (more volume, more predictable)
        if london_session or ny_session:
            score += 16.0
        elif asian_session:
            score += 10.0
        else:
            score += 5.0
        
        # Overlay sessions (overlaps between major sessions)
        if (7 <= entry_hour < 8) or (13 <= entry_hour < 17):
            score += 4.0  # Highest liquidity overlap
        
        return min(score, 20.0)
    
    @staticmethod
    def calculate_confluence_score(
        h1_trend: str,
        m5_signal: str,
        market_regime: MarketRegime,
        m5_data: TimeframeData,
        h1_data: TimeframeData,
        entry_hour: int,
        average_volume: float = 1000000
    ) -> ConfluenceScore:
        """Calculate total confluence score (0-100)"""
        
        # Score each factor
        trend_score = ConfluenceScorer.score_trend_alignment(h1_trend, m5_signal, market_regime)
        structure_score = ConfluenceScorer.score_structure_break(m5_data, m5_signal)
        volatility_score = ConfluenceScorer.score_volatility_condition(m5_data, h1_data, market_regime)
        volume_score = ConfluenceScorer.score_volume_spike(m5_data, average_volume)
        session_score = ConfluenceScorer.score_session_alignment(entry_hour, m5_signal)
        
        # Total
        total = trend_score + structure_score + volatility_score + volume_score + session_score
        
        # Recommendation based on total score
        if total >= 85:
            recommendation = "STRONG BUY" if m5_signal == "UP" else "STRONG SELL"
            confidence = min(95, total)
        elif total >= 70:
            recommendation = "BUY" if m5_signal == "UP" else "SELL"
            confidence = min(85, total * 0.95)
        elif total >= 50:
            recommendation = "NEUTRAL"
            confidence = 50
        elif total >= 35:
            recommendation = "SELL" if m5_signal == "UP" else "BUY"
            confidence = 40
        else:
            recommendation = "STRONG SELL" if m5_signal == "UP" else "STRONG BUY"
            confidence = 20
        
        return ConfluenceScore(
            trend_alignment_score=round(trend_score, 1),
            structure_break_score=round(structure_score, 1),
            volatility_condition_score=round(volatility_score, 1),
            volume_spike_score=round(volume_score, 1),
            session_alignment_score=round(session_score, 1),
            total_score=round(total, 1),
            recommendation=recommendation,
            confidence=round(confidence, 1)
        )


class StrategyEngine:
    """Main strategy intelligence engine"""
    
    def __init__(self):
        self.regime_detector = MarketRegimeDetector()
        self.mtf_analyzer = MultiTimeframeAnalyzer()
        self.confluence_scorer = ConfluenceScorer()
    
    def generate_signal(
        self,
        symbol: str,
        h1_data: TimeframeData,
        m5_data: TimeframeData,
        entry_hour: Optional[int] = None,
        average_volume: float = 1000000,
        min_confluence_threshold: float = 60.0
    ) -> Optional[StrategySignal]:
        """Generate complete strategy signal with all confluence factors"""
        
        if entry_hour is None:
            entry_hour = datetime.utcnow().hour
        
        # Step 1: Detect market regime
        regime = self.regime_detector.detect_regime(h1_data, m5_data)
        
        # Step 2: Get H1 trend confirmation
        h1_trend = self.mtf_analyzer.get_h1_trend(h1_data)
        
        # Step 3: Get M5 entry signal (must align with H1)
        m5_signal = self.mtf_analyzer.get_m5_entry_signal(m5_data, h1_trend)
        
        # If no entry signal from M5, return None
        if m5_signal == "NEUTRAL":
            return None
        
        # Step 4: Calculate confluence score
        confluence = self.confluence_scorer.calculate_confluence_score(
            h1_trend, m5_signal, regime, m5_data, h1_data, entry_hour, average_volume
        )
        
        # Step 5: Filter by minimum confluence threshold
        if confluence.total_score < min_confluence_threshold:
            return None
        
        # Step 6: Calculate entry/exit levels
        if m5_signal == "UP":
            entry_price = m5_data.close
            stop_loss = m5_data.bollinger_lower
            take_profit = m5_data.bollinger_upper
            signal_type = SignalType.BUY
        else:
            entry_price = m5_data.close
            stop_loss = m5_data.bollinger_upper
            take_profit = m5_data.bollinger_lower
            signal_type = SignalType.SELL
        
        # Risk-Reward ratio
        risk = abs(entry_price - stop_loss)
        reward = abs(take_profit - entry_price)
        rr_ratio = reward / risk if risk > 0 else 0.0
        
        # Expiry (4 hour candles for M5 signals)
        expiry = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        expiry = expiry.replace(hour=(expiry.hour + 4) % 24)
        
        return StrategySignal(
            symbol=symbol,
            signal_type=signal_type,
            market_regime=regime,
            confluence_score=confluence,
            h1_trend=h1_trend,
            m5_signal=m5_signal,
            entry_price=round(entry_price, 5),
            stop_loss=round(stop_loss, 5),
            take_profit=round(take_profit, 5),
            risk_reward_ratio=round(rr_ratio, 2),
            timestamp=datetime.utcnow(),
            expiry_time=expiry,
            strategy_name="Multi-Timeframe Confluence"
        )
    
    def batch_analyze_symbols(
        self,
        symbols_data: Dict[str, Dict[str, TimeframeData]],  # {symbol: {timeframe: data}}
        min_confluence_threshold: float = 60.0
    ) -> List[StrategySignal]:
        """Analyze multiple symbols and return all valid signals"""
        signals = []
        
        for symbol, timeframe_data in symbols_data.items():
            if "H1" in timeframe_data and "M5" in timeframe_data:
                signal = self.generate_signal(
                    symbol,
                    timeframe_data["H1"],
                    timeframe_data["M5"],
                    min_confluence_threshold=min_confluence_threshold
                )
                if signal:
                    signals.append(signal)
        
        return signals
