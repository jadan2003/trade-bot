# JIBU FX Trading Bot API Specification

## Overview
Complete REST API for controlling the professional trading bot engine with multi-timeframe confluence signals, dynamic risk management, and automated trade execution.

**Base URL**: `http://localhost:8000/api/bot`

---

## Core Endpoints

### 1. Get Bot Status
```
GET /api/bot/status
```

**Description**: Get comprehensive bot status including configuration, state, recent signals, and open trades.

**Response** (200 OK):
```json
{
  "is_running": false,
  "broker_status": "connected",
  "session": "CLOSED",
  "config": {
    "is_active": false,
    "risk_per_trade": 1.0,
    "max_trades_per_day": 3,
    "max_daily_loss": 3.0,
    "max_drawdown": 5.0,
    "confluence_threshold": 60,
    "trading_pairs": ["EURUSD", "GBPUSD", "USDJPY"],
    "allow_london": true,
    "allow_ny": true
  },
  "state": {
    "is_running": false,
    "trades_today": 0,
    "daily_pnl": 0.0,
    "active_trades": 0,
    "consecutive_losses": 0,
    "last_signal": null,
    "last_signal_time": null,
    "session": "CLOSED",
    "next_session_start": "2026-02-13T08:00:00"
  },
  "recent_signals": [],
  "open_trades": 0,
  "timestamp": "2026-02-12T19:00:00.123456"
}
```

---

### 2. Start Bot
```
POST /api/bot/start
```

**Description**: Start the trading bot. The bot will begin analyzing pairs and generating signals during London/NY sessions.

**Request Body**: None

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Bot starting",
  "timestamp": "2026-02-12T19:00:00.123456"
}
```

**Error Responses**:
- `400 Bad Request`: Bot already running
- `500 Internal Server Error`: Failed to initialize bot

---

### 3. Stop Bot
```
POST /api/bot/stop
```

**Description**: Stop the trading bot completely. The bot will not generate new signals. Existing positions will NOT be closed unless they hit TP/SL.

**Request Body**: None

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Bot stopped",
  "timestamp": "2026-02-12T19:00:00.123456"
}
```

---

### 4. Pause Bot
```
POST /api/bot/pause
```

**Description**: Pause trading without stopping the bot. The bot will:
- Stop generating NEW entry signals
- Continue managing existing open positions (exits only)
- Resume when `/api/bot/resume` is called

**Use Case**: Market filter or news event - you want to pause new entries but let winners run.

**Request Body**: None

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Bot paused - new entries blocked",
  "timestamp": "2026-02-12T19:00:00.123456"
}
```

---

### 5. Resume Bot
```
POST /api/bot/resume
```

**Description**: Resume trading after a pause. Bot will start generating entry signals again.

**Request Body**: None

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Bot resumed - trading active",
  "timestamp": "2026-02-12T19:00:00.123456"
}
```

---

### 6. Emergency Kill Switch
```
POST /api/bot/kill-switch
```

**Description**: **EMERGENCY STOP** - Immediately close ALL open positions and disable the bot.

**⚠️ WARNING**: This will force-close all trades immediately. Use only in critical situations.

**Request Body**: None

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Kill switch activated - all positions closed",
  "timestamp": "2026-02-12T19:00:00.123456"
}
```

---

## Configuration Endpoints

### 7. Get Bot Configuration
```
GET /api/bot/config
```

**Description**: Retrieve current bot configuration parameters.

**Response** (200 OK):
```json
{
  "is_active": false,
  "risk_per_trade": 1.0,
  "max_trades_per_day": 3,
  "max_daily_loss": 3.0,
  "max_drawdown": 5.0,
  "confluence_threshold": 60,
  "trading_pairs": ["EURUSD", "GBPUSD", "USDJPY"],
  "allow_london": true,
  "allow_ny": true,
  "timestamp": "2026-02-12T19:00:00.123456"
}
```

---

### 8. Update Bot Configuration
```
POST /api/bot/config
```

**Description**: Update bot configuration. All fields are optional - only changed values need to be sent.

**Request Body**:
```json
{
  "risk_per_trade": 1.5,
  "max_trades_per_day": 5,
  "max_daily_loss": 5.0,
  "max_drawdown": 7.0,
  "confluence_threshold": 65,
  "trading_pairs": ["EURUSD", "GBPUSD", "USDJPY", "NZDUSD"],
  "allow_london": true,
  "allow_ny": true
}
```

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Configuration updated",
  "updates": {
    "risk_per_trade": 1.5,
    "max_trades_per_day": 5,
    "max_daily_loss": 5.0,
    "max_drawdown": 7.0,
    "confluence_threshold": 65,
    "trading_pairs": ["EURUSD", "GBPUSD", "USDJPY", "NZDUSD"]
  },
  "timestamp": "2026-02-12T19:00:00.123456"
}
```

**Field Descriptions**:

| Field | Type | Range | Description |
|-------|------|-------|-------------|
| `risk_per_trade` | float | 0.1 - 5.0 | % of balance risked per trade |
| `max_trades_per_day` | int | 1 - 10 | Maximum trades in one session |
| `max_daily_loss` | float | 1.0 - 10.0 | % daily loss threshold before stopping |
| `max_drawdown` | float | 2.0 - 20.0 | % drawdown limit from peak equity |
| `confluence_threshold` | int | 40 - 100 | Signal confidence score (0-100) |
| `trading_pairs` | array | - | Pairs to analyze: EURUSD, GBPUSD, USDJPY |
| `allow_london` | bool | - | Enable London session (08:00-17:00 UTC) |
| `allow_ny` | bool | - | Enable NY session (13:00-22:00 UTC) |

---

## Data Endpoints

### 9. Get Recent Signals
```
GET /api/bot/signals?limit=10
```

**Description**: Get recent trading signals generated by the bot.

**Query Parameters**:
- `limit` (optional, int): Number of signals to return (default: 10, max: 50)

**Response** (200 OK):
```json
[
  {
    "pair": "EURUSD",
    "direction": "BUY",
    "confidence": 72,
    "h1_bias": "UPTREND",
    "m5_setup": "BREAKOUT_UP",
    "components": {
      "h1_trend_score": 40,
      "m5_breakout_score": 30,
      "rsi_score": 20,
      "volatility_score": 10,
      "rsi_status": "NEUTRAL"
    },
    "timestamp": "2026-02-12T19:00:00.123456"
  }
]
```

---

### 10. Get Active Trades
```
GET /api/bot/trades
```

**Description**: Get all currently open trades managed by the bot.

**Response** (200 OK):
```json
{
  "count": 1,
  "trades": [
    {
      "ticket": 123456,
      "pair": "EURUSD",
      "direction": "BUY",
      "volume": 0.5,
      "entry_price": 1.0856,
      "current_price": 1.0871,
      "sl": 1.0831,
      "tp": 1.0906,
      "pnl": 7.50,
      "pnl_percent": 1.45
    }
  ],
  "timestamp": "2026-02-12T19:00:00.123456"
}
```

---

### 11. Get Session Information
```
GET /api/bot/session-info
```

**Description**: Get detailed information about current/next trading sessions.

**Response** (200 OK):
```json
{
  "is_trading": false,
  "current_session": "CLOSED",
  "current_time_utc": "2026-02-12T22:35:00.123456",
  "current_hour": 22,
  "time_remaining_in_session": null,
  "next_session_start": "2026-02-13T08:00:00.123456",
  "time_until_next_session": "0:25:30.123456",
  "london_hours": "08:00-17:00 UTC",
  "ny_hours": "13:00-22:00 UTC"
}
```

---

## Signal Generation Algorithm

### Confluence Scoring (0-100)
The bot uses multi-timeframe analysis:

1. **H1 Trend (40 pts)**: EMA 50/200 crossover for trend bias
   - Uptrend: Price > EMA50 > EMA200 = +40 pts
   - Downtrend: Price < EMA50 < EMA200 = +40 pts

2. **M5 Breakout (30 pts)**: Structure break detection
   - New high/low vs prior 5-candle high/low threshold = +30 pts

3. **RSI Confirmation (20 pts)**: Overbought/oversold avoidance
   - RSI in 30-70 zone (optimal entry) = +20 pts
   - Overbought/oversold = +0 pts (can still trade)

4. **Volatility Filter (10 pts)**: Minimum movement requirement
   - ATR > 0.5% of price = +10 pts
   - Low volatility = +0 pts (no signal)

**Signal Triggered When**:
- Total score ≥ confluence_threshold (default 60)
- H1 trend direction aligns with M5 breakout direction
- Volatility filter passes

---

## Risk Management Rules

### Position Sizing
```
Lot Size = (Account Balance × Risk% ) / (SL pips × Pip Value)
```

Example: $10k account, 1% risk, 10 pip SL
```
Lot = ($10,000 × 0.01) / (10 × $0.1) = 1.0 lot
```

### Entry Validation (6-Point Checklist)
❌ Blocks entry if ANY of these fail:
1. Daily loss > max_daily_loss% → **TRADE BLOCKED**
2. Drawdown > max_drawdown% → **TRADE BLOCKED**
3. Already at max_trades_per_day → **TRADE BLOCKED**
4. ≥3 consecutive losses → **TRADE PAUSED** (manual override needed)
5. Position size too large (>10:1 leverage) → **TRADE BLOCKED**
6. Invalid lot calculation → **TRADE BLOCKED**

### Stop Loss & Take Profit
- **SL**: Structure-based or ATR × 1.5
- **TP1**: Entry + (SL distance) = 1:1 Risk/Reward
- **TP2**: Entry + (SL distance × 2) = 2:1 Risk/Reward
- Exit at TP1 closes 50% position
- Exit at TP2 closes remaining 50% with trailing stop

---

## Trading Sessions

### London Session
- **Hours**: 08:00 - 17:00 UTC
- **Days**: Monday - Friday
- **Characteristics**: Lower volatility, structural moves, strong trends

### New York Session
- **Hours**: 13:00 - 22:00 UTC (1:00 AM - 10:00 AM EST)
- **Days**: Monday - Friday
- **Characteristics**: High volatility, breakouts, liquidity

### Overlap (NY + London)
- **Hours**: 13:00 - 17:00 UTC
- **Characteristics**: Highest volatility and liquidity

The bot will only generate signals during these windows. Outside these times, TP/SL exits are still processed.

---

## Example Workflow

### 1. Check Status
```bash
GET /api/bot/status
→ is_running: false, open_trades: 0
```

### 2. Update Configuration
```bash
POST /api/bot/config
{
  "risk_per_trade": 1.5,
  "max_trades_per_day": 5
}
```

### 3. Start Bot
```bash
POST /api/bot/start
→ Bot begins analyzing EURUSD, GBPUSD, USDJPY during London/NY sessions
```

### 4. Monitor Signals
```bash
GET /api/bot/signals?limit=5
→ Returns recent signals with confidence scores
```

### 5. Monitor Trades
```bash
GET /api/bot/trades
→ Shows active positions, P&L, TP/SL levels
```

### 6. Pause if Needed (news event)
```bash
POST /api/bot/pause
→ New entries blocked, existing trades managed
```

### 7. Resume
```bash
POST /api/bot/resume
→ Trading resumes
```

### 8. Emergency Stop
```bash
POST /api/bot/kill-switch
→ All positions closed immediately
```

---

## Error Handling

### Common Error Responses

**400 Bad Request**: Bot not initialized
```json
{
  "detail": "Bot not initialized"
}
```

**400 Bad Request**: Bot already running
```json
{
  "detail": "Bot is already running"
}
```

**500 Internal Server Error**: Broker connection issue
```json
{
  "detail": "Broker connection failed"
}
```

---

## Integration with Frontend

### Display In Bot Control Panel
- Real-time bot status (running / stopped / paused)
- Current session (LONDON / NY / CLOSED)
- Time to next session
- Recent signals list with confidence scores
- Active trades with entry/SL/TP levels
- Daily P&L and risk metrics

### Control Buttons
- START → POST /api/bot/start
- STOP → POST /api/bot/stop  
- PAUSE → POST /api/bot/pause
- RESUME → POST /api/bot/resume
- KILL SWITCH → POST /api/bot/kill-switch (red button, requires confirmation)

### Configuration Modal
- Risk per trade (slider 0.1-5%)
- Max trades per day (spinner 1-10)
- Max daily loss (input in %)
- Max drawdown (input in %)
- Confluence threshold (slider 40-100)
- Trading pairs (multi-select)
- Session selection checkboxes

---

## Technical Details

### Architecture
- **TradingBot**: Main orchestrator (async event loop, 5-second cycles)
- **SignalEngine**: Multi-timeframe analysis (H1 trend + M5 entry)
- **RiskManager**: Position sizing and limit enforcement
- **ExecutionEngine**: Order placement and management
- **SessionFilter**: Trading hours validation

### MT5 Integration
- Real-time candle data for H1/M5 analysis
- Live position tracking
- Real order execution with slippage tolerance
- Account equity and balance monitoring

### Async Design
- Non-blocking background task
- Can be started/stopped independently
- Graceful pause/resume without losing state
- Emergency kill switch for critical situations

---

## Performance Metrics

- **Analysis Cycle**: 5 seconds (checks all pairs)
- **Signal Generation**: < 100ms per pair
- **Order Execution**: Typically < 500ms including slippage
- **Broker Latency**: ~20ms average to MetaQuotes Demo
- **CPU Usage**: < 10% (Python asyncio)
- **Memory Usage**: ~150MB runtime

---

## Safety Features

1. **Risk Limits**: Daily loss, drawdown, max trades per day
2. **Spread Filter**: Rejects trades if spread > 3 pips
3. **Position Sizing**: Prevents over-leverage (max 10:1)
4. **Consecutive Loss Counter**: Pauses after 3 losses
5. **Session Validation**: Only trades during London/NY hours
6. **Kill Switch**: Emergency position closure
7. **Pause Mode**: Stop new entries while managing exits

---

## Notes

- All times in UTC (Coordinated Universal Time)
- Bot runs in background - can be left running overnight
- Use pause/resume for news events without stopping completely
- Configuration changes take effect immediately
- Signals are logged for review and backtesting
- All trades are recorded in MT5 terminal for audit trail

