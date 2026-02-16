"""
FastAPI Backend Server for JIBU FX
Real-time trading API with WebSocket support + PostgreSQL persistence + Safety Systems
"""
from dotenv import load_dotenv
import os

# Load environment variables from .env file FIRST
load_dotenv()

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import asyncio
import logging
from datetime import datetime
from engine.data_streamer import data_streamer, StreamUpdate
from engine.broker_mt5 import MT5Broker
from engine.health_monitor import get_health_monitor
from config.database import init_db, health_check
from config.logging import LoggerSetup, get_audit_logger

# Import routers
from api.routes import trading, risk, portfolio, orders, analytics, strategies, safety, settings, logs, bot, debug

# Import trading bot
from engine.trading_bot import TradingBot, BotConfig

# ============================================================================
# Initialize Logging System
# ============================================================================
LoggerSetup.setup(
    log_dir="logs",
    console_level=os.getenv("LOG_LEVEL", "INFO"),
    file_level=os.getenv("FILE_LOG_LEVEL", "DEBUG"),
    json_format=os.getenv("JSON_LOGGING", "false").lower() == "true",
    max_bytes=int(os.getenv("LOG_MAX_BYTES", "10485760")),
    backup_count=int(os.getenv("LOG_BACKUP_COUNT", "30"))
)

logger = LoggerSetup.get_logger(__name__)
audit_logger = get_audit_logger()

# Global broker and streaming tasks
broker = None
streaming_tasks = []
health_monitor = None


# Lifespan context manager
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    global broker, streaming_tasks, health_monitor
    
    logger.info("[START] JIBU FX Backend Starting...")
    
    # Initialize health monitor
    try:
        health_monitor = get_health_monitor()
        health_monitor.beat()
        logger.info("[OK] Health monitor initialized")
    except Exception as e:
        logger.error(f"[ERR] Health monitor initialization error: {e}")
    
    # Initialize database
    try:
        logger.info("[DB] Initializing database...")
        init_db()
        if health_check():
            logger.info("[OK] Database initialized and healthy")
            if health_monitor:
                health_monitor.database_monitor.on_connect()
        else:
            logger.warning("[WARN] Database connection check failed, continuing...")
            if health_monitor:
                health_monitor.database_monitor.on_disconnect("Health check failed")
    except Exception as e:
        logger.error(f"[ERR] Database initialization error: {e}")
        if health_monitor:
            health_monitor.database_monitor.on_disconnect(str(e))
    
    # Initialize broker on startup
    try:
        login = int(os.getenv("MT5_LOGIN", "0"))
        password = os.getenv("MT5_PASSWORD", "")
        server = os.getenv("MT5_SERVER", "")
        
        if login and password and server:
            broker = MT5Broker(login, password, server)
            if broker.connect():
                logger.info("[OK] Broker connected")
                if health_monitor:
                    health_monitor.broker_monitor.on_connect()
                
                # Start streaming
                symbols = os.getenv("TRADING_SYMBOLS", "EURUSD,GBPUSD,XAUUSD").split(",")
                tasks = await data_streamer.start_streaming(broker, "default", symbols)
                streaming_tasks.extend(tasks)
            else:
                logger.warning("[WARN] Broker connection failed")
                if health_monitor:
                    health_monitor.broker_monitor.on_disconnect("Connection failed")
        else:
            logger.warning("Broker credentials not configured")
    except Exception as e:
        logger.warning(f"Broker initialization skipped: {e}")
        if health_monitor:
            health_monitor.broker_monitor.on_disconnect(str(e))
    
    # Start heartbeat task
    heartbeat_task = asyncio.create_task(_heartbeat_loop())
    streaming_tasks.append(heartbeat_task)
    
    # Initialize trading bot (but don't start it - user controls via API)
    try:
        if broker and broker.connected:
            logger.info("[BOT] Initializing trading bot engine...")
            # The bot will be lazily initialized on first use via /api/bot/start
            # We initialize the module here to verify imports work
            from api.routes.bot import get_or_create_bot
            logger.info("[OK] Trading bot module ready")
        else:
            logger.warning("[WARN] Broker not connected, trading bot will be unavailable")
    except Exception as e:
        logger.error(f"[ERR] Trading bot initialization error: {e}")
    
    yield
    
    logger.info("[STOP] JIBU FX Backend Shutting down...")
    data_streamer.stop_streaming()
    for task in streaming_tasks:
        task.cancel()
    if broker and broker.connected:
        broker.disconnect()
    logger.info("[OK] Backend shutdown complete")


async def _heartbeat_loop():
    """Background heartbeat task"""
    while True:
        try:
            await asyncio.sleep(30)  # Every 30 seconds
            if health_monitor:
                health_monitor.beat()
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Heartbeat error: {e}")


# Create FastAPI app
app = FastAPI(
    title="JIBU FX Trading API",
    description="Algorithmic Forex Trading Engine Backend with Safety Systems",
    version="3.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://localhost:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Health check endpoint - basic
@app.get("/health")
async def health_check_endpoint():
    """Basic health check endpoint"""
    global health_monitor
    if not health_monitor:
        return {
            "status": "initializing",
            "timestamp": datetime.utcnow().isoformat(),
            "service": "JIBU FX Trading Backend v3.0"
        }
    
    overall_status = health_monitor.get_overall_status()
    return {
        "status": overall_status.value,
        "timestamp": datetime.utcnow().isoformat(),
        "service": "JIBU FX Trading Backend v3.0",
        "database": "connected" if health_monitor.database_monitor.is_connected else "disconnected",
        "broker": "connected" if health_monitor.broker_monitor.is_connected else "disconnected",
        "uptime_seconds": int(health_monitor.heartbeat.get_uptime().total_seconds())
    }


app.include_router(trading.router, prefix="/api/trading", tags=["Trading"])
app.include_router(risk.router, prefix="/api/risk", tags=["Risk Management"])
app.include_router(portfolio.router, prefix="/api/portfolio", tags=["Portfolio"])
app.include_router(orders.router, prefix="/api/orders", tags=["Orders"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])
app.include_router(strategies.router, prefix="/api/strategies", tags=["Strategies"])
app.include_router(safety.router, tags=["Safety Management"])
app.include_router(settings.router, tags=["Settings"])
app.include_router(logs.router, prefix="/api/logs", tags=["Logs"])
app.include_router(bot.router, prefix="/api/bot", tags=["Bot Status"])
app.include_router(debug.router, tags=["Debug"])


# WebSocket manager for real-time updates
class ConnectionManager:
    def __init__(self):
        self.active_connections: dict = {}
    
    async def connect(self, account_id: str, websocket: WebSocket):
        await websocket.accept()
        if account_id not in self.active_connections:
            self.active_connections[account_id] = []
        self.active_connections[account_id].append(websocket)
        logger.info(f"WebSocket connected: {account_id}")
    
    def disconnect(self, account_id: str, websocket: WebSocket):
        if account_id in self.active_connections:
            self.active_connections[account_id].remove(websocket)
        logger.info(f"WebSocket disconnected: {account_id}")
    
    async def broadcast(self, account_id: str, message: dict):
        if account_id in self.active_connections:
            for connection in self.active_connections[account_id]:
                try:
                    await connection.send_json(message)
                except Exception as e:
                    logger.error(f"Broadcast error: {e}")


manager = ConnectionManager()


# WebSocket for real-time updates
@app.websocket("/ws/trading/{account_id}")
async def websocket_endpoint(websocket: WebSocket, account_id: str):
    """WebSocket connection for real-time trading updates"""
    await manager.connect(account_id, websocket)
    
    # Create callback for streamer
    async def on_update(update: StreamUpdate):
        await manager.broadcast(account_id, {
            "type": update.update_type,
            "data": update.data,
            "timestamp": update.timestamp.isoformat()
        })
    
    data_streamer.subscribe(account_id, on_update)
    
    try:
        while True:
            # Receive client messages (for subscriptions, etc)
            data = await websocket.receive_json()
            
            if data.get("type") == "subscribe":
                logger.info(f"Subscribe to: {data.get('channels')}")
            elif data.get("type") == "unsubscribe":
                logger.info(f"Unsubscribe from: {data.get('channels')}")
    
    except WebSocketDisconnect:
        manager.disconnect(account_id, websocket)
        data_streamer.unsubscribe(account_id, on_update)
        logger.info(f"WebSocket disconnected for {account_id}")
    except Exception as e:
        logger.error(f"WebSocket error for {account_id}: {e}", exc_info=True)
        manager.disconnect(account_id, websocket)


# Error handling
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
