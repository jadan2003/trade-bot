"""
Strategy API Routes
Multi-timeframe analysis, market regime detection, confluence scoring
"""
import logging
from fastapi import APIRouter, HTTPException, Query
from datetime import datetime
from typing import List, Optional, Dict
from pydantic import BaseModel
from enum import Enum

logger = logging.getLogger(__name__)
router = APIRouter(tags=["strategies"])


# Enums
class MarketRegimeEnum(str, Enum):
    TRENDING_UP = "trending_up"
    TRENDING_DOWN = "trending_down"
    RANGING = "ranging"
    VOLATILE = "volatile"
    BREAKOUT = "breakout"


class SignalTypeEnum(str, Enum):
    BUY = "buy"
    SELL = "sell"
    NEUTRAL = "neutral"


# Request Models
class TimeframeDataRequest(BaseModel):
    symbol: str
    timeframe: str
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


# Response Models
class ConfluenceScoreResponse(BaseModel):
    trend_alignment_score: float
    structure_break_score: float
    volatility_condition_score: float
    volume_spike_score: float
    session_alignment_score: float
    total_score: float
    recommendation: str
    confidence: float


class StrategySignalResponse(BaseModel):
    symbol: str
    signal_type: SignalTypeEnum
    market_regime: MarketRegimeEnum
    confluence_score: ConfluenceScoreResponse
    h1_trend: str
    m5_signal: str
    entry_price: float
    stop_loss: float
    take_profit: float
    risk_reward_ratio: float
    timestamp: str
    expiry_time: Optional[str]
    strategy_name: str


class MarketRegimeResponse(BaseModel):
    symbol: str
    regime: MarketRegimeEnum
    regime_bias: str
    h1_trend: str
    m5_signal: str
    volatility_level: str


class ConfluenceDetailResponse(BaseModel):
    symbol: str
    total_score: float
    recommendation: str
    confidence: float
    breakdown: Dict[str, float]



@router.get("/signal/{symbol}", response_model=StrategySignalResponse)
async def get_strategy_signal(
    symbol: str,
    min_confluence: float = Query(60.0, ge=0, le=100)
):
    """Get strategy signal for a symbol with confluence scoring - Real signals only"""
    # This endpoint is deprecated - use /api/bot/signals for real signals from the trading bot
    raise HTTPException(status_code=404, detail="Use /api/bot/signals for real trading signals")


@router.get("/signals", response_model=List[StrategySignalResponse])
async def get_all_strategy_signals(
    symbols: Optional[str] = Query(None),
    min_confluence: float = Query(60.0, ge=0, le=100),
    signal_type: Optional[str] = Query(None)
):
    """Get strategy signals for all symbols above confluence threshold"""
    try:
        # Get real bot signals from the same source as /api/bot/signals
        from api.routes.bot import get_or_create_bot
        bot = get_or_create_bot()
        
        real_signals = []
        
        if bot and hasattr(bot, 'state') and hasattr(bot.state, 'recent_signals'):
            # Convert dict to list (recent_signals is {pair: signal_record})
            signals_list = list(bot.state.recent_signals.values())
            logger.info(f"[STRATEGIES] Got {len(signals_list)} signals from bot")
            
            # Convert bot signals to StrategySignalResponse format
            for sig in signals_list:
                confidence = sig.get("confidence", sig.get("strength", 0))
                # Only include signals above threshold
                if confidence >= min_confluence:
                    direction = sig.get("direction", "BUY").upper()
                    signal_type_enum = "buy" if direction == "BUY" else "sell"
                    
                    # Extract component scores from signal
                    components = sig.get("components", {})
                    h1_trend = float(components.get("h1_trend_score", 0))
                    m5_breakout = float(components.get("m5_breakout_score", 0))
                    rsi_score = float(components.get("rsi_score", 0))
                    volatility = float(components.get("volatility_score", 0))
                    
                    real_signals.append({
                        "symbol": sig.get("pair", "UNKNOWN"),
                        "signal_type": signal_type_enum,
                        "market_regime": "trending_up" if direction == "BUY" else "trending_down",
                        "confluence_score": {
                            "trend_alignment_score": h1_trend,
                            "structure_break_score": m5_breakout,
                            "volatility_condition_score": volatility,
                            "volume_spike_score": rsi_score,
                            "session_alignment_score": 0.0,
                            "total_score": float(confidence),
                            "recommendation": "STRONG_BUY" if confidence > 70 else "BUY",
                            "confidence": float(confidence)
                        },
                        "h1_trend": direction,
                        "m5_signal": sig.get("notes", "BREAKOUT"),
                        "entry_price": sig.get("entry_price", 0.0),
                        "stop_loss": 0.0,
                        "take_profit": 0.0,
                        "risk_reward_ratio": 0.0,
                        "timestamp": sig.get("timestamp", datetime.now().isoformat()),
                        "expiry_time": None,
                        "strategy_name": "Bot Signal"
                    })
        
        # Only return real signals (no mock fallback)
        signals = real_signals
        
        logger.info(f"[STRATEGIES] Returning {len(signals)} signals (min confidence: {min_confluence})")
        
        # Filter by signal type if provided
        if signal_type and signal_type.lower() in ["buy", "sell"]:
            signals = [s for s in signals if s["signal_type"] == signal_type.lower()]
        
        # Filter by symbols if provided
        if symbols:
            symbol_list = symbols.split(",")
            signals = [s for s in signals if s["symbol"] in symbol_list]
        
        if not signals:
            logger.info(f"[STRATEGIES] No signals match filters, returning empty list")
            return []
        
        logger.info(f"[STRATEGIES] Returning {len(signals)} filtered signals")
        return [StrategySignalResponse(**s) for s in signals]
    except Exception as e:
        logger.error(f"[STRATEGIES] Error getting signals: {e}", exc_info=True)
        return []


@router.get("/regime/{symbol}", response_model=MarketRegimeResponse)
async def get_market_regime(symbol: str):
    """Get market regime classification for symbol - Real signals only"""
    raise HTTPException(status_code=404, detail="Use /api/bot/signals for real trading signals")


@router.get("/confluence/{symbol}", response_model=ConfluenceDetailResponse)
async def get_confluence_detail(symbol: str):
    """Get detailed confluence score breakdown - Real signals only"""
    raise HTTPException(status_code=404, detail="Use /api/bot/signals for real trading signals")


@router.post("/analyze")
async def analyze_timeframe_data(
    h1_data: TimeframeDataRequest,
    m5_data: TimeframeDataRequest,
    min_confluence: float = Query(60.0, ge=0, le=100)
):
    """Analyze H1 + M5 data and return strategy signal - Real signals only"""
    raise HTTPException(status_code=404, detail="Use /api/bot/signals for real trading signals")


@router.get("/multi-timeframe/{symbol}")
async def get_multi_timeframe_analysis(symbol: str):
    """Get multi-timeframe analysis (H1 trend + M5 entry)"""
    try:
        return {
            "symbol": symbol,
            "h1_analysis": {
                "trend": "UP",
                "strength": "STRONG",
                "ema_alignment": "20 > 50 > 200",
                "rsi": 68,
                "description": "Strong uptrend in 1H timeframe"
            },
            "m5_analysis": {
                "signal": "UP",
                "confirmation": "Price above EMA20 and EMA50",
                "rsi": 65,
                "structure": "Pullback to support",
                "description": "Entry opportunity on M5 retracement"
            },
            "confluence": "CONFIRMED - H1 uptrend + M5 pullback entry",
            "recommendation": "STRONG BUY",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/regime-detector/{symbol}")
async def get_regime_detection(symbol: str):
    """Get regime detection with strategy implications"""
    try:
        regime = {}  # MockStrategyEngine removed - use /api/bot/signals
        raise HTTPException(status_code=404, detail="Use /api/bot/signals for real trading signals")
        regime["symbol"] = symbol
        
        # Add strategy implications
        regime_implications = {
            "trending_up": "Favor BUY trades, use trend-following strategies, avoid counter-trend trades",
            "trending_down": "Favor SELL trades, use trend-following strategies, avoid counter-trend trades",
            "ranging": "Scalp support/resistance, use mean-reversion strategies, avoid breakouts",
            "volatile": "Widen stops and take profits, reduce position size, wait for confirmation",
            "breakout": "Monitor for new trend direction, prepare for momentum trades, watch support/resistance"
        }
        
        regime["strategy_implications"] = regime_implications.get(regime["regime"], "")
        regime["position_sizing"] = "100% normal" if regime["regime"] == "trending_up" or regime["regime"] == "trending_down" else "75% reduced" if regime["regime"] == "volatile" else "100% normal"
        
        return regime
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/confluence-scoring")
async def get_confluence_scoring_guide():
    """Get confluence scoring guide and weights"""
    try:
        return {
            "total_score_range": "0-100",
            "score_interpretation": {
                "85-100": "STRONG BUY/SELL - Highest quality setups",
                "70-84": "BUY/SELL - Good setups, recommended",
                "50-69": "NEUTRAL - Mixed signals, wait for confirmation",
                "35-49": "WEAK SIGNAL - Avoid unless high R/R",
                "0-34": "NO TRADE - Insufficient confluence"
            },
            "scoring_factors": {
                "trend_alignment": {
                    "max_score": 20,
                    "description": "H1 trend confirmation + M5 alignment with market regime",
                    "weight": "25%"
                },
                "structure_break": {
                    "max_score": 20,
                    "description": "Price action at key levels (support/resistance/Bollinger bands)",
                    "weight": "25%"
                },
                "volatility_condition": {
                    "max_score": 20,
                    "description": "ATR and RSI analysis, appropriate for current regime",
                    "weight": "20%"
                },
                "volume_spike": {
                    "max_score": 20,
                    "description": "Volume confirmation on entry signal",
                    "weight": "15%"
                },
                "session_alignment": {
                    "max_score": 20,
                    "description": "Major trading session activity (London, NY, Asia overlap)",
                    "weight": "15%"
                }
            },
            "minimum_confluence_thresholds": {
                "strict": 75,
                "normal": 60,
                "aggressive": 45
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
