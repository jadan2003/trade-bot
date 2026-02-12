"""
Strategy API Routes
Multi-timeframe analysis, market regime detection, confluence scoring
"""
from fastapi import APIRouter, HTTPException, Query
from datetime import datetime
from typing import List, Optional, Dict
from pydantic import BaseModel
from enum import Enum

router = APIRouter(prefix="/api/strategies", tags=["strategies"])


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


# Mock Strategy Engine
class MockStrategyEngine:
    """Mock engine for demo purposes"""
    
    @staticmethod
    def get_mock_signal() -> Dict:
        """Generate realistic mock signal"""
        return {
            "symbol": "EUR/USD",
            "signal_type": "buy",
            "market_regime": "trending_up",
            "h1_trend": "UP",
            "m5_signal": "UP",
            "entry_price": 1.0892,
            "stop_loss": 1.0832,
            "take_profit": 1.0952,
            "risk_reward_ratio": 2.0,
            "confluence_score": {
                "trend_alignment_score": 19.0,
                "structure_break_score": 18.0,
                "volatility_condition_score": 17.0,
                "volume_spike_score": 19.0,
                "session_alignment_score": 18.0,
                "total_score": 91.0,
                "recommendation": "STRONG BUY",
                "confidence": 92.5
            },
            "timestamp": datetime.utcnow().isoformat(),
            "expiry_time": None,
            "strategy_name": "Multi-Timeframe Confluence"
        }
    
    @staticmethod
    def get_mock_signals() -> List[Dict]:
        """Generate multiple mock signals"""
        symbols = ["EUR/USD", "GBP/USD", "XAU/USD"]
        signals = []
        
        for i, symbol in enumerate(symbols):
            signal = {
                "symbol": symbol,
                "signal_type": "buy" if i % 2 == 0 else "sell",
                "market_regime": "trending_up" if i % 2 == 0 else "ranging",
                "h1_trend": "UP" if i % 2 == 0 else "DOWN",
                "m5_signal": "UP" if i % 2 == 0 else "DOWN",
                "entry_price": 1.0892 + (i * 0.05),
                "stop_loss": 1.0832 + (i * 0.05),
                "take_profit": 1.0952 + (i * 0.05),
                "risk_reward_ratio": 2.0 + (i * 0.2),
                "confluence_score": {
                    "trend_alignment_score": 18.0 + i,
                    "structure_break_score": 16.0 + i,
                    "volatility_condition_score": 17.0 + i,
                    "volume_spike_score": 18.0 + i,
                    "session_alignment_score": 17.0 + i,
                    "total_score": 86.0 + i,
                    "recommendation": "STRONG BUY" if i % 2 == 0 else "BUY",
                    "confidence": 88.0 + i
                },
                "timestamp": datetime.utcnow().isoformat(),
                "expiry_time": None,
                "strategy_name": "Multi-Timeframe Confluence"
            }
            signals.append(signal)
        
        return signals
    
    @staticmethod
    def get_mock_regime() -> Dict:
        """Get mock market regime"""
        return {
            "symbol": "EUR/USD",
            "regime": "trending_up",
            "regime_bias": "UP",
            "h1_trend": "UP",
            "m5_signal": "UP",
            "volatility_level": "moderate",
            "timestamp": datetime.utcnow().isoformat()
        }


@router.get("/signal/{symbol}", response_model=StrategySignalResponse)
async def get_strategy_signal(
    symbol: str,
    min_confluence: float = Query(60.0, ge=0, le=100)
):
    """Get strategy signal for a symbol with confluence scoring"""
    try:
        signal = MockStrategyEngine.get_mock_signal()
        signal["symbol"] = symbol
        
        if signal["confluence_score"]["total_score"] < min_confluence:
            raise HTTPException(status_code=404, detail=f"No signal above {min_confluence} confidence")
        
        return StrategySignalResponse(**signal)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/signals", response_model=List[StrategySignalResponse])
async def get_all_strategy_signals(
    symbols: Optional[str] = Query(None),
    min_confluence: float = Query(60.0, ge=0, le=100),
    signal_type: Optional[str] = Query(None)
):
    """Get strategy signals for all symbols above confluence threshold"""
    try:
        signals = MockStrategyEngine.get_mock_signals()
        
        # Filter by min confluence
        signals = [s for s in signals if s["confluence_score"]["total_score"] >= min_confluence]
        
        # Filter by signal type if provided
        if signal_type:
            signals = [s for s in signals if s["signal_type"] == signal_type.lower()]
        
        # Filter by symbols if provided
        if symbols:
            symbol_list = symbols.split(",")
            signals = [s for s in signals if s["symbol"] in symbol_list]
        
        if not signals:
            raise HTTPException(status_code=404, detail="No signals found matching criteria")
        
        return [StrategySignalResponse(**s) for s in signals]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/regime/{symbol}", response_model=MarketRegimeResponse)
async def get_market_regime(symbol: str):
    """Get market regime classification for symbol"""
    try:
        regime = MockStrategyEngine.get_mock_regime()
        regime["symbol"] = symbol
        return MarketRegimeResponse(**regime)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/confluence/{symbol}", response_model=ConfluenceDetailResponse)
async def get_confluence_detail(symbol: str):
    """Get detailed confluence score breakdown"""
    try:
        signal = MockStrategyEngine.get_mock_signal()
        confluence = signal["confluence_score"]
        
        return ConfluenceDetailResponse(
            symbol=symbol,
            total_score=confluence["total_score"],
            recommendation=confluence["recommendation"],
            confidence=confluence["confidence"],
            breakdown={
                "trend_alignment": confidence["trend_alignment_score"],
                "structure_break": confluence["structure_break_score"],
                "volatility_condition": confluence["volatility_condition_score"],
                "volume_spike": confluence["volume_spike_score"],
                "session_alignment": confluence["session_alignment_score"]
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze")
async def analyze_timeframe_data(
    h1_data: TimeframeDataRequest,
    m5_data: TimeframeDataRequest,
    min_confluence: float = Query(60.0, ge=0, le=100)
):
    """Analyze H1 + M5 data and return strategy signal"""
    try:
        if h1_data.symbol != m5_data.symbol:
            raise HTTPException(status_code=400, detail="H1 and M5 data must be for same symbol")
        
        # Return mock signal
        signal = MockStrategyEngine.get_mock_signal()
        signal["symbol"] = h1_data.symbol
        
        if signal["confluence_score"]["total_score"] < min_confluence:
            return {"message": f"Confluence score {signal['confluence_score']['total_score']} below threshold {min_confluence}"}
        
        return StrategySignalResponse(**signal)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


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
        regime = MockStrategyEngine.get_mock_regime()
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
