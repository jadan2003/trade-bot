"""
Signal Engine - Multi-timeframe confluence signal generation
H1 (Trend) + M5 (Entry) scoring system
"""

import logging
import MetaTrader5 as mt5
from typing import Dict, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass  
class Signal:
    """Trading signal"""
    pair: str
    direction: str  # BUY or SELL
    confidence: int  # 0-100
    h1_bias: str  # UPTREND, DOWNTREND, NEUTRAL
    m5_setup: str  # BREAKOUT, PULLBACK, etc
    components: Dict  # Breakdown of all checks


class SignalEngine:
    """Generate trading signals based on confluence"""
    
    # Technical parameters
    EMA_FAST = 50
    EMA_SLOW = 200
    RSI_PERIOD = 14
    ATR_PERIOD = 14
    
    RSI_OVERBOUGHT = 70
    RSI_OVERSOLD = 30
    
    @staticmethod
    def get_h1_bias(pair: str) -> tuple[str, int]:
        """
        Get H1 trend bias - are we in uptrend, downtrend, or neutral?
        Returns: (bias, score)
        """
        try:
            # Fetch enough bars for 200-period EMA (+ buffer)
            rates = mt5.copy_rates_from_pos(pair, mt5.TIMEFRAME_H1, 0, 250)
            if rates is None or len(rates) < SignalEngine.EMA_SLOW:
                logger.info(f"[H1-{pair}] Not enough bars: {len(rates) if rates else 0} < {SignalEngine.EMA_SLOW}")
                return "NEUTRAL", 5  # Default partial credit
            
            closes = [r['close'] for r in rates]
            
            # Calculate EMAs
            ema_fast = SignalEngine._calculate_ema(closes, SignalEngine.EMA_FAST)
            ema_slow = SignalEngine._calculate_ema(closes, SignalEngine.EMA_SLOW)
            
            if ema_fast is None or ema_slow is None:
                logger.info(f"[H1-{pair}] EMA calculation failed - EMA_FAST: {ema_fast}, EMA_SLOW: {ema_slow}")
                return "NEUTRAL", 5  # Default partial credit
            
            current_close = closes[-1]
            bias_score = 0
            
            # Bias determination
            logger.info(f"[H1-{pair}] Current: {current_close}, EMA_FAST: {ema_fast}, EMA_SLOW: {ema_slow}")
            
            if ema_fast > ema_slow and current_close > ema_fast:
                bias = "UPTREND"
                bias_score = 40  # Strong uptrend evidence
            elif ema_fast < ema_slow and current_close < ema_fast:
                bias = "DOWNTREND"
                bias_score = 40  # Strong downtrend evidence
            else:
                bias = "NEUTRAL"
                bias_score = 5  # Give partial credit for at least having data
            
            return bias, bias_score
            
        except Exception as e:
            logger.error(f"Error calculating H1 bias for {pair}: {e}")
            return "NEUTRAL", 5  # Default partial credit on error
    
    @staticmethod
    def get_m5_entry_setup(pair: str) -> tuple[str, int, str]:
        """
        Get M5 entry setup - break of structure, pullback, etc.
        Returns: (setup_type, score, direction)
        """
        try:
            rates = mt5.copy_rates_from_pos(pair, mt5.TIMEFRAME_M5, 0, 50)
            if rates is None or len(rates) < 30:
                return "UNKNOWN", 0, "NONE"
            
            closes = [r['close'] for r in rates]
            highs = [r['high'] for r in rates]
            lows = [r['low'] for r in rates]
            
            # Check for breakout (last 5 candles make new high/low)
            recent_high = max(highs[-5:])
            recent_low = min(lows[-5:])
            prior_high = max(highs[-15:-5])
            prior_low = min(lows[-15:-5])
            
            current_close = closes[-1]
            direction = "NONE"
            setup_score = 0
            setup_type = "NONE"
            
            if current_close > prior_high and recent_high > prior_high:
                setup_type = "BREAKOUT_UP"
                setup_score = 30
                direction = "BUY"
            elif current_close < prior_low and recent_low < prior_low:
                setup_type = "BREAKOUT_DOWN"
                setup_score = 30
                direction = "SELL"
            else:
                setup_type = "NO_BREAKOUT"
                setup_score = 0
            
            return setup_type, setup_score, direction
            
        except Exception as e:
            logger.error(f"Error calculating M5 setup for {pair}: {e}")
            return "UNKNOWN", 0, "NONE"
    
    @staticmethod
    def get_rsi_confirmation(pair: str, timeframe: int) -> tuple[int, str]:
        """
        Get RSI confirmation - is RSI confirming entry (not overextended)?
        Returns: (score, status)
        """
        try:
            rates = mt5.copy_rates_from_pos(pair, timeframe, 0, SignalEngine.RSI_PERIOD + 5)
            if rates is None or len(rates) < SignalEngine.RSI_PERIOD:
                return 0, "UNKNOWN"
            
            closes = [r['close'] for r in rates]
            rsi = SignalEngine._calculate_rsi(closes, SignalEngine.RSI_PERIOD)
            
            if rsi is None:
                return 0, "UNKNOWN"
            
            # Good entry: RSI not overbought on BUY, not oversold on SELL
            if SignalEngine.RSI_OVERSOLD < rsi < SignalEngine.RSI_OVERBOUGHT:
                return 20, "NEUTRAL"  # Best zone for entry
            elif rsi > SignalEngine.RSI_OVERBOUGHT:
                return 10, "OVERBOUGHT"  # Still tradeable, just higher risk
            elif rsi < SignalEngine.RSI_OVERSOLD:
                return 10, "OVERSOLD"  # Still tradeable, just higher risk
            
            return 10, "UNKNOWN"  # Default positive score
            
        except Exception as e:
            logger.error(f"Error calculating RSI: {e}")
            return 10, "UNKNOWN"  # Default positive score on error
    
    @staticmethod
    def get_volatility_filter(pair: str) -> tuple[int, bool]:
        """
        Get ATR volatility filter - avoid low-volatility environments
        Returns: (score, is_volatile_enough)
        """
        try:
            rates = mt5.copy_rates_from_pos(pair, mt5.TIMEFRAME_H1, 0, SignalEngine.ATR_PERIOD + 5)
            if rates is None or len(rates) < SignalEngine.ATR_PERIOD:
                return 5, False  # Give default positive score
            
            atr = SignalEngine._calculate_atr(rates, SignalEngine.ATR_PERIOD)
            
            if atr is None or atr <= 0:
                return 5, False  # Give default positive score even if ATR calc fails
            
            # Normalize ATR to a percentage
            current_price = rates[-1]['close']
            if current_price <= 0:
                return 5, False
                
            atr_percent = (atr / current_price) * 100
            
            # Require at least 0.3% ATR for trading (lowered from 0.5%)
            if atr_percent > 0.3:
                return 10, True
            
            return 5, False  # Give partial credit for lower volatility
            
        except Exception as e:
            logger.error(f"Error calculating volatility: {e}")
            return 5, False  # Default positive score on error
    
    @staticmethod
    def generate_signal(pair: str, confidence_threshold: int = 40) -> Optional[Signal]:
        """
        Generate trading signal using confluence scoring
        Requires multiple confirmations to trigger
        """
        try:
            # Get all components
            h1_bias, h1_score = SignalEngine.get_h1_bias(pair)
            m5_setup, m5_score, m5_direction = SignalEngine.get_m5_entry_setup(pair)
            rsi_score, rsi_status = SignalEngine.get_rsi_confirmation(pair, mt5.TIMEFRAME_M5)
            volatility_score, is_volatile = SignalEngine.get_volatility_filter(pair)
            
            logger.info(f"[SIGNAL-DEBUG-{pair}] H1: {h1_bias}({h1_score}), M5: {m5_setup}({m5_score}), RSI: {rsi_status}({rsi_score}), Vol: ({volatility_score})")
            
            # Confluence scoring (raw out of 100, then normalize to 0-100)
            # Max scores: H1=40, M5=30, RSI=20, Volatility=10 = 100 total
            total_score = h1_score + m5_score + rsi_score + volatility_score

            # Normalize to 0-100 scale (divide by max possible raw score of 100)
            normalized_score = int((total_score / 100) * 100) if total_score > 0 else 0

            logger.info(f"[SIGNAL-SCORE-{pair}] Raw: {total_score}, Normalized: {normalized_score}, Threshold: {confidence_threshold}")
            
            # Check against threshold (which is 0-100)
            if normalized_score < confidence_threshold:
                logger.info(f"[SIGNAL-REJECTED-{pair}] Below threshold ({normalized_score} < {confidence_threshold})")
                return None  # Below threshold

            # Prefer aligned signals, but allow strong signals regardless of alignment
            # Use M5 direction if it's a valid signal (not "NONE"), otherwise use H1 bias
            if m5_direction and m5_direction != "NONE":
                direction = m5_direction
            else:
                # Fallback to H1 bias for direction
                direction = "BUY" if h1_bias == "UPTREND" else "SELL" if h1_bias == "DOWNTREND" else None

            logger.info(f"[SIGNAL-DIRECTION-{pair}] M5 direction: {m5_direction}, H1 bias: {h1_bias}, Final: {direction}, M5 setup: {m5_setup}")
            
            # Only reject if we have no direction and score is not very high (>70)
            # High scores (>70) can trade on H1 bias alone even without M5 breakout
            if not direction:
                if normalized_score > 70:
                    # Strong signal, can trade on H1 bias alone
                    direction = "BUY" if h1_bias == "UPTREND" else "SELL"
                    logger.info(f"[SIGNAL-STRONG-BIAS-{pair}] Using H1 bias ({h1_bias}) due to strong score ({normalized_score})")
                else:
                    logger.info(f"[SIGNAL-REJECTED-{pair}] No valid direction ({direction})")
                    return None

            logger.info(f"[SIGNAL-APPROVED-{pair}] {direction} @ {normalized_score}/100")
            
            return Signal(
                pair=pair,
                direction=direction,
                confidence=normalized_score,
                h1_bias=h1_bias,
                m5_setup=m5_setup,
                components={
                    'h1_trend_score': h1_score,
                    'h1_trend_max': 40,
                    'm5_breakout_score': m5_score,
                    'm5_breakout_max': 30,
                    'rsi_score': rsi_score,
                    'rsi_max': 20,
                    'volatility_score': volatility_score,
                    'volatility_max': 10,
                    'rsi_status': rsi_status,
                }
            )
            
        except Exception as e:
            logger.error(f"Error generating signal for {pair}: {e}")
            return None
    
    @staticmethod
    def _calculate_ema(closes: list, period: int) -> Optional[float]:
        """Calculate Exponential Moving Average"""
        if len(closes) < period:
            return None
        
        multiplier = 2.0 / (period + 1)
        ema = sum(closes[:period]) / period
        
        for close in closes[period:]:
            ema = (close * multiplier) + (ema * (1 - multiplier))
        
        return ema
    
    @staticmethod
    def _calculate_rsi(closes: list, period: int) -> Optional[float]:
        """Calculate Relative Strength Index"""
        if len(closes) < period + 1:
            return None
        
        deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]
        gains = [d if d > 0 else 0 for d in deltas]
        losses = [abs(d) if d < 0 else 0 for d in deltas]
        
        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period
        
        for i in range(period, len(deltas)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        
        if avg_loss == 0:
            return 100 if avg_gain > 0 else 50
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi
    
    @staticmethod
    def _calculate_atr(rates: list, period: int) -> Optional[float]:
        """Calculate Average True Range"""
        if len(rates) < period:
            return None
        
        tr_values = []
        for i in range(1, len(rates)):
            high = rates[i]['high']
            low = rates[i]['low']
            close_prev = rates[i-1]['close']
            
            tr = max(
                high - low,
                abs(high - close_prev),
                abs(low - close_prev)
            )
            tr_values.append(tr)
        
        atr = sum(tr_values[-period:]) / period
        return atr
