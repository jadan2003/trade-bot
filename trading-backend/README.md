# JIBU FX Trading Backend

Professional-grade algorithmic forex trading engine with real-time risk management, position tracking, and performance analytics.

## 🏗️ Architecture

```
trading-backend/
├── engine/                      # Core trading logic
│   ├── risk_manager.py          # ✅ Risk controls & validation
│   ├── state_machine.py         # ✅ Trade lifecycle (Pending→Active→Closed)
│   ├── signals.py               # ✅ Signal detection & validation
│   ├── position_manager.py      # ✅ Active position tracking
│   ├── execution_manager.py     # ✅ Order execution & fills
│   ├── portfolio_manager.py     # ✅ Account metrics & P&L
│   ├── session_filter.py        # ✅ Trading session restrictions
│   └── volatility_filter.py     # ✅ Volatility-based filtering
│
├── models/                      # Database models
│   ├── trade.py                 # Trade lifecycle model
│   ├── risk_config.py           # Risk configuration per account
│   ├── portfolio.py             # Portfolio/account model
│   └── base.py                  # Base model with common fields
│
├── api/                         # FastAPI routes
│   └── routes/
│       ├── trading.py           # ✅ Trade management endpoints
│       ├── risk.py              # ✅ Risk config & monitoring
│       ├── portfolio.py         # ✅ Portfolio analytics
│       └── orders.py            # ✅ Order execution endpoints
│
├── config/                      # Configuration files
├── utils/                       # Utility functions
├── main.py                      # FastAPI application
├── requirements.txt             # Python dependencies
└── README.md                    # This file
```

## ✨ Key Features

### 1. Risk Management Engine (Non-Negotiable)
- ✅ **Risk per Trade**: % based position sizing
- ✅ **Daily Loss Limit**: USD and % based thresholds
- ✅ **Max Drawdown Protection**: Account-level circuit breaker
- ✅ **Max Open Trades**: Position count limiter
- ✅ **Spread Filter**: Reject trades on wide spreads
- ✅ **Session Restrictions**: London/NY/Asian session filters
- ✅ **Adaptive Risk Reduction**: Auto-reduce after consecutive losses
- ✅ **Consecutive Loss Limit**: Stop trading after N losses

### 2. Trade Lifecycle Management
```
PENDING → FILLED → ACTIVE → PARTIAL_CLOSE → CLOSED
                     ↓
                 BREAKEVEN_SET
                     ↓
                TRAILING_ACTIVATED
```
- ✅ Full state machine with validation
- ✅ Partial close tracking
- ✅ Break-even stop automation
- ✅ Trailing stop logic
- ✅ Position monitoring

### 3. Trading Signals Engine
- ✅ **Breakout Signals**: Volume + resistance confirmation
- ✅ **Pullback Detection**: Fibonacci retracement support
- ✅ **Trend Continuation**: EMA-based identification
- ✅ **Signal Strength**: 0-100 confidence scoring
- ✅ **RR Calculation**: Automatic reward/risk ratios

### 4. Position Management
- ✅ Real-time position tracking
- ✅ Active P&L calculation
- ✅ Trailing stop automation
- ✅ Break-even management
- ✅ Partial close recording

### 5. Portfolio Analytics
- ✅ Win rate calculation
- ✅ Profit factor computation
- ✅ Sharpe ratio tracking
- ✅ Recovery factor metrics
- ✅ Drawdown monitoring
- ✅ Equity curve generation

### 6. Session Management
- ✅ London session (08:00-17:00 GMT)
- ✅ NY session (13:00-22:00 GMT)
- ✅ Asian session (23:00-08:00 GMT)
- ✅ Session-specific trading rules
- ✅ No-trade windows

### 7. Volatility Filtering
- ✅ ATR-based volatility classification
- ✅ Adaptive position sizing
- ✅ Dynamic stop loss adjustment
- ✅ Volatility score calculation

## 🚀 API Endpoints

### Trading Endpoints
```
POST   /api/trading/open              # Open trade
POST   /api/trading/close             # Close trade
PUT    /api/trading/update            # Update SL/TP
GET    /api/trading/active            # Get active trades
GET    /api/trading/{ticket}          # Get trade details
POST   /api/trading/partial-close     # Partial close
```

### Risk Management Endpoints
```
GET    /api/risk/config/{account_id}         # Get risk config
PUT    /api/risk/config/{account_id}         # Update risk config
GET    /api/risk/violations                  # Check violations
POST   /api/risk/pause-trading               # Pause trading
POST   /api/risk/resume-trading              # Resume trading
GET    /api/risk/daily-loss/{account_id}     # Daily loss tracking
GET    /api/risk/drawdown/{account_id}       # Drawdown metrics
```

### Portfolio Endpoints
```
GET    /api/portfolio/{account_id}/overview          # Overview
GET    /api/portfolio/{account_id}/performance       # Performance metrics
GET    /api/portfolio/{account_id}/equity-curve      # Equity curve
GET    /api/portfolio/{account_id}/monthly-returns   # Monthly returns
GET    /api/portfolio/{account_id}/statistics        # Detailed stats
```

### Order Endpoints
```
POST   /api/orders/create             # Create order
GET    /api/orders/pending            # Pending orders
GET    /api/orders/history            # Order history
DELETE /api/orders/{ticket}           # Cancel order
GET    /api/orders/statistics         # Execution stats
```

### Real-time WebSocket
```
WS     /ws/trading/{account_id}       # Real-time updates
```

## 📦 Installation

1. **Clone & Setup**
```bash
cd trading-backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

2. **Install Dependencies**
```bash
pip install -r requirements.txt
```

3. **Configure Environment**
```bash
cp .env.example .env
# Edit .env with your settings
```

4. **Run Backend Server**
```bash
python main.py
# Server runs on http://localhost:8000
```

## 🔗 Integration with Frontend

The React frontend communicates with the backend via REST API and WebSocket:

```javascript
// Example: Get active trades
const response = await fetch('http://localhost:8000/api/trading/active');
const trades = await response.json();

// Example: Update risk config
await fetch('http://localhost:8000/api/risk/config/account-123', {
  method: 'PUT',
  body: JSON.stringify({
    risk_per_trade: 2.0,
    max_daily_loss_percent: 5.0
  })
});

// Example: WebSocket real-time updates
const ws = new WebSocket('ws://localhost:8000/ws/trading/account-123');
ws.onmessage = (event) => {
  console.log('Real-time update:', event.data);
};
```

## 🎯 Trading Workflow

### 1. Signal Detection
```python
from engine.signals import SignalsEngine

signal = SignalsEngine.detect_breakout(
    current_price=1.0892,
    resistance=1.0910,
    support=1.0865,
    ema50=1.0878,
    ema200=1.0845
)
```

### 2. Risk Validation
```python
from engine.risk_manager import RiskManager

risk_mgr = RiskManager(config)
allowed, violations = risk_mgr.execute_full_risk_check(
    spread_pip=0.8,
    rr=2.0,
    position_value=10000,
    account_balance=52847.32
)
```

### 3. Trade Execution
```python
from engine.execution_manager import ExecutionManager
from engine.state_machine import TradeStateMachine

exec_mgr = ExecutionManager()
order = exec_mgr.create_order('T-2847', 'EUR/USD', 1.0, 1.0892, 'Market', 'BUY')
exec_mgr.send_order('T-2847')
exec_mgr.fill_order('T-2847', 1.0892, slippage=0.1)

# Track state
sm = TradeStateMachine('T-2847')
sm.transition(TradeState.PENDING, "Order created")
sm.transition(TradeState.FILLED, "Order filled")
sm.transition(TradeState.ACTIVE, "Position opened")
```

### 4. Position Monitoring
```python
from engine.position_manager import PositionManager

pos_mgr = PositionManager()
position = pos_mgr.open_position(
    'T-2847', 'EUR/USD', 1.0, 1.0892, 1.0832, 1.0931, 'BUY'
)

# Update prices
pos_mgr.update_prices({'T-2847': 1.0910})

# Check conditions
if position.is_at_target():
    print("Take profit hit!")
```

### 5. Portfolio Analytics
```python
from engine.portfolio_manager import PortfolioManager

portfolio = PortfolioManager('ACC-123', 50000)
portfolio.record_trade_result(pnl=270.00, is_winning=True)
portfolio.update_equity(current_equity=50270, open_positions_pnl=100)

stats = portfolio.get_performance_summary()
```

## 🧪 Testing

```bash
# Run tests
pytest tests/

# With coverage
pytest --cov=engine tests/
```

## 📊 Performance Expectations

- **Order Processing**: < 100ms
- **Risk Check**: < 50ms
- **Position Update**: < 20ms
- **API Response**: < 200ms
- **WebSocket Latency**: < 500ms

## 🔒 Security

- ✅ Environment variable configuration
- ✅ CORS middleware
- ✅ Input validation (Pydantic)
- ✅ Error handling
- ✅ Logging all operations

## 📈 Next Steps

1. **Database Integration**: Connect to PostgreSQL/SQLite
2. **MT5 Integration**: Connect real broker API
3. **Backtesting Engine**: Validate strategies
4. **Advanced Analytics**: Machine learning models
5. **Alerts & Notifications**: Email/SMS alerts

## 📝 License

Private - JIBU FX Trading System

## 🤝 Support

For issues or questions, refer to the main JIBU FX documentation.
