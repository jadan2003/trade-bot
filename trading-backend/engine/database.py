"""
SQLite Database Layer
Persistent storage for trades, equity history, and bot sessions
"""

import sqlite3
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

# Database path
DB_PATH = Path(__file__).parent.parent / "data" / "trading.db"
DB_PATH.parent.mkdir(exist_ok=True)


class TradingDatabase:
    """SQLite database for persistent trade storage"""
    
    SCHEMA_VERSION = 1
    
    def __init__(self, db_path: Path = DB_PATH):
        """Initialize database connection"""
        self.db_path = db_path
        self.connection = None
        self._initialize()
    
    def _initialize(self):
        """Initialize database with schema"""
        self.connection = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        
        # Enable WAL mode for production-grade SQLite
        cursor = self.connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        self.connection.commit()
        
        # Check if schema exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'")
        schema_exists = cursor.fetchone() is not None
        
        if not schema_exists:
            self._create_schema()
            logger.info(f"[DB] Created new trading database at {self.db_path} (WAL mode enabled)")
        else:
            # Verify schema version
            cursor.execute("SELECT version FROM schema_version LIMIT 1")
            result = cursor.fetchone()
            if result and result[0] == self.SCHEMA_VERSION:
                logger.info(f"[DB] Connected to trading database v{self.SCHEMA_VERSION} (WAL mode enabled)")
            else:
                logger.warning(f"[DB] Schema version mismatch - migrations may be needed")
    
    def _create_schema(self):
        """Create database schema"""
        cursor = self.connection.cursor()
        
        # Schema version table
        cursor.execute("""
            CREATE TABLE schema_version (
                version INTEGER NOT NULL
            )
        """)
        cursor.execute(f"INSERT INTO schema_version (version) VALUES ({self.SCHEMA_VERSION})")
        
        # Trades table - core ledger of all closed trades
        cursor.execute("""
            CREATE TABLE trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket INTEGER UNIQUE NOT NULL,
                pair TEXT NOT NULL,
                direction TEXT NOT NULL,
                entry_price REAL NOT NULL,
                exit_price REAL NOT NULL,
                lot_size REAL NOT NULL,
                pnl REAL NOT NULL,
                rr_ratio REAL,
                strategy TEXT,
                entry_time TEXT NOT NULL,
                exit_time TEXT NOT NULL,
                entry_hour INTEGER,
                day_of_week TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Indexes for performance
        cursor.execute("CREATE INDEX idx_trades_exit_time ON trades(exit_time)")
        cursor.execute("CREATE INDEX idx_trades_pair ON trades(pair)")
        cursor.execute("CREATE INDEX idx_trades_entry_time ON trades(entry_time)")
        cursor.execute("CREATE INDEX idx_trades_strategy ON trades(strategy)")
        
        # Daily equity snapshots - needed for Sharpe, drawdown, etc.
        cursor.execute("""
            CREATE TABLE daily_equity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT UNIQUE NOT NULL,
                equity REAL NOT NULL,
                daily_pnl REAL NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("CREATE INDEX idx_equity_date ON daily_equity(date)")
        
        # Bot sessions - track restarts and uptime
        cursor.execute("""
            CREATE TABLE bot_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_time TEXT NOT NULL,
                end_time TEXT,
                starting_balance REAL,
                ending_balance REAL,
                trades_count INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("CREATE INDEX idx_sessions_start ON bot_sessions(start_time)")
        
        self.connection.commit()
        logger.info("[DB] Schema created successfully")
    
    def save_trade(self, trade_data: Dict) -> bool:
        """Save a closed trade to database with explicit transaction
        
        Returns:
            True if trade was saved OR already exists (idempotent)
            False only if non-duplicate error occurred
        """
        try:
            cursor = self.connection.cursor()
            
            # Explicit transaction for durability
            cursor.execute("BEGIN")
            cursor.execute("""
                INSERT INTO trades (
                    ticket, pair, direction, entry_price, exit_price,
                    lot_size, pnl, rr_ratio, strategy, entry_time, exit_time,
                    entry_hour, day_of_week
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trade_data.get('ticket'),
                trade_data.get('pair'),
                trade_data.get('direction'),
                trade_data.get('entry_price'),
                trade_data.get('exit_price'),
                trade_data.get('lot_size'),
                trade_data.get('pnl'),
                trade_data.get('rr_ratio'),
                trade_data.get('strategy', 'CONFLUENT'),
                trade_data.get('entry_time'),
                trade_data.get('exit_time'),
                trade_data.get('entry_hour'),
                trade_data.get('day_of_week')
            ))
            cursor.execute("COMMIT")
            
            logger.info(f"[DB] Saved trade: {trade_data.get('pair')} {trade_data.get('direction')} #{trade_data.get('ticket')} PnL={trade_data.get('pnl'):.2f}")
            return True
        
        except sqlite3.IntegrityError as e:
            """Duplicate ticket - trade already exists. This is IDEMPOTENT and safe."""
            cursor.execute("ROLLBACK")
            logger.debug(f"[DB] Trade #{trade_data.get('ticket')} already exists in database (idempotent, safe to ignore)")
            return True  # Return True: trade IS persisted, just a duplicate attempt
        
        except Exception as e:
            """Unexpected error - transaction failed and was rolled back."""
            cursor.execute("ROLLBACK")
            logger.error(f"[DB] ❌ CRITICAL: Unexpected error saving trade #{trade_data.get('ticket')}: {e}")
            return False
    
    def get_all_trades(self) -> List[Dict]:
        """Load all closed trades from database (for analytics)"""
        try:
            cursor = self.connection.cursor()
            cursor.execute("SELECT * FROM trades ORDER BY exit_time ASC")  # Chronological
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"[DB] Error loading all trades: {e}")
            return []
    
    def get_trades_with_details(self) -> List[Dict]:
        """Load all trades with details needed for analytics calculation
        
        Returns trades in chronological order for proper equity curve building
        """
        try:
            cursor = self.connection.cursor()
            cursor.execute("""
                SELECT 
                    ticket,
                    pair,
                    direction,
                    entry_price,
                    exit_price,
                    lot_size,
                    pnl,
                    rr_ratio,
                    strategy,
                    entry_time,
                    exit_time,
                    entry_hour,
                    day_of_week
                FROM trades 
                ORDER BY exit_time ASC
            """)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"[DB] Error loading trades for analytics: {e}")
            return []
    
    def get_trades_by_date_range(self, start_date: str, end_date: str) -> List[Dict]:
        """Get trades within date range"""
        try:
            cursor = self.connection.cursor()
            cursor.execute("""
                SELECT * FROM trades 
                WHERE exit_time >= ? AND exit_time < ?
                ORDER BY exit_time DESC
            """, (start_date, end_date))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"[DB] Error loading trades: {e}")
            return []
    
    def save_daily_equity(self, date: str, equity: float, daily_pnl: float) -> bool:
        """Save daily equity snapshot"""
        try:
            cursor = self.connection.cursor()
            
            cursor.execute("BEGIN")
            cursor.execute("""
                INSERT OR REPLACE INTO daily_equity (date, equity, daily_pnl)
                VALUES (?, ?, ?)
            """, (date, equity, daily_pnl))
            cursor.execute("COMMIT")
            return True
        except Exception as e:
            cursor.execute("ROLLBACK")
            logger.error(f"[DB] Error saving daily equity: {e}")
            return False
    
    def get_daily_equity(self, num_days: int = 30) -> List[Dict]:
        """Get last N days of equity history"""
        try:
            cursor = self.connection.cursor()
            cursor.execute("""
                SELECT * FROM daily_equity 
                ORDER BY date DESC 
                LIMIT ?
            """, (num_days,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"[DB] Error loading daily equity: {e}")
            return []
    
    def start_session(self, starting_balance: float) -> int:
        """Start a new bot session, return session id"""
        try:
            cursor = self.connection.cursor()
            start_time = datetime.utcnow().isoformat() + "Z"  # UTC timestamp with Z suffix
            
            cursor.execute("BEGIN")
            cursor.execute("""
                INSERT INTO bot_sessions (start_time, starting_balance)
                VALUES (?, ?)
            """, (start_time, starting_balance))
            cursor.execute("COMMIT")
            
            session_id = cursor.lastrowid
            logger.info(f"[DB] Started session #{session_id} with balance {starting_balance:.2f}")
            return session_id
        except Exception as e:
            cursor.execute("ROLLBACK")
            logger.error(f"[DB] Error starting session: {e}")
            return -1
    
    def end_session(self, session_id: int, ending_balance: float, trades_count: int = 0) -> bool:
        """End current bot session"""
        try:
            cursor = self.connection.cursor()
            end_time = datetime.utcnow().isoformat() + "Z"  # UTC timestamp with Z suffix
            
            cursor.execute("BEGIN")
            cursor.execute("""
                UPDATE bot_sessions 
                SET end_time = ?, ending_balance = ?, trades_count = ?
                WHERE id = ?
            """, (end_time, ending_balance, trades_count, session_id))
            cursor.execute("COMMIT")
            
            logger.info(f"[DB] Ended session #{session_id} with balance {ending_balance:.2f}")
            return True
        except Exception as e:
            cursor.execute("ROLLBACK")
            logger.error(f"[DB] Error ending session: {e}")
            return False
    
    def get_current_session(self) -> Optional[Dict]:
        """Get last unclosed session"""
        try:
            cursor = self.connection.cursor()
            cursor.execute("""
                SELECT * FROM bot_sessions 
                WHERE end_time IS NULL
                ORDER BY start_time DESC
                LIMIT 1
            """)
            row = cursor.fetchone()
            return dict(row) if row else None
        except Exception as e:
            logger.error(f"[DB] Error loading current session: {e}")
            return None
    
    def get_starting_balance(self) -> float:
        """Get the starting balance of the first session"""
        try:
            cursor = self.connection.cursor()
            cursor.execute("""
                SELECT starting_balance FROM bot_sessions 
                WHERE starting_balance > 0
                ORDER BY start_time ASC 
                LIMIT 1
            """)
            result = cursor.fetchone()
            return result[0] if result else 10000.0  # Default fallback
        except Exception as e:
            logger.error(f"[DB] Error getting starting balance: {e}")
            return 10000.0
    
    def get_all_daily_equity(self) -> List[Dict]:
        """Load all daily equity snapshots for equity curve"""
        try:
            cursor = self.connection.cursor()
            cursor.execute("""
                SELECT date, equity, daily_pnl 
                FROM daily_equity 
                ORDER BY date ASC
            """)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"[DB] Error loading daily equity: {e}")
            return []
    
    def get_trade_stats(self) -> Dict:
        """Calculate trade statistics"""
        try:
            cursor = self.connection.cursor()
            
            # Basic stats
            cursor.execute("SELECT COUNT(*) as count FROM trades")
            total_trades = dict(cursor.fetchone())['count']
            
            cursor.execute("SELECT SUM(pnl) as total_pnl FROM trades")
            total_pnl = dict(cursor.fetchone())['total_pnl'] or 0.0
            
            cursor.execute("SELECT COUNT(*) as count FROM trades WHERE pnl > 0")
            winning_trades = dict(cursor.fetchone())['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM trades WHERE pnl <= 0")
            losing_trades = dict(cursor.fetchone())['count']
            
            cursor.execute("SELECT AVG(pnl) as avg_pnl FROM trades")
            avg_pnl = dict(cursor.fetchone())['avg_pnl'] or 0.0
            
            win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0.0
            
            return {
                'total_trades': total_trades,
                'total_pnl': round(total_pnl, 2),
                'winning_trades': winning_trades,
                'losing_trades': losing_trades,
                'win_rate': round(win_rate, 2),
                'avg_pnl': round(avg_pnl, 2)
            }
        except Exception as e:
            logger.error(f"[DB] Error calculating stats: {e}")
            return {}
    
    def close(self):
        """Close database connection"""
        if self.connection:
            self.connection.close()
            logger.info("[DB] Database connection closed")


# Global database instance
_db_instance: Optional[TradingDatabase] = None


def get_database() -> TradingDatabase:
    """Get or create global database instance"""
    global _db_instance
    if _db_instance is None:
        _db_instance = TradingDatabase()
    return _db_instance


def load_all_trades_from_db() -> List[Dict]:
    """Data-access layer: Load ALL trades from database in chronological order
    
    Single source of truth for analytics calculations.
    """
    try:
        db = get_database()
        cursor = db.connection.cursor()
        cursor.execute("""
            SELECT * FROM trades 
            ORDER BY exit_time ASC
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        logger.error(f"[DB] Error loading trades: {e}")
        return []


def load_daily_equity_history() -> List[Dict]:
    """Data-access layer: Load daily equity snapshots for metrics
    
    Used for Sharpe, Sortino, drawdown calculations.
    """
    try:
        db = get_database()
        cursor = db.connection.cursor()
        cursor.execute("""
            SELECT * FROM daily_equity 
            ORDER BY date ASC
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        logger.error(f"[DB] Error loading daily equity: {e}")
        return []
