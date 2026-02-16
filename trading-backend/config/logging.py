"""
Structured Logging System
JSON logging, rotation, levels, and context tracking
"""
import logging
import logging.handlers
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from functools import wraps
import os


class JSONFormatter(logging.Formatter):
    """JSON-formatted logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON"""
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add extra fields if present
        if hasattr(record, 'account_id'):
            log_data["account_id"] = record.account_id
        if hasattr(record, 'trade_id'):
            log_data["trade_id"] = record.trade_id
        if hasattr(record, 'symbol'):
            log_data["symbol"] = record.symbol
        if hasattr(record, 'context'):
            log_data["context"] = record.context
        
        # Add exception if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(log_data)


class ContextFilter(logging.Filter):
    """Add context information to logs"""
    
    def __init__(self):
        super().__init__()
        self.context: Dict[str, Any] = {}
    
    def filter(self, record: logging.LogRecord) -> bool:
        """Add context to record"""
        for key, value in self.context.items():
            setattr(record, key, value)
        return True
    
    def set_context(self, **kwargs):
        """Set context variables"""
        self.context.update(kwargs)
    
    def clear_context(self):
        """Clear context"""
        self.context.clear()


class LoggerSetup:
    """Setup and configure logging"""
    
    _loggers: Dict[str, logging.Logger] = {}
    _context_filter: Optional[ContextFilter] = None
    
    @classmethod
    def setup(
        cls,
        log_dir: str = "logs",
        console_level: str = "INFO",
        file_level: str = "DEBUG",
        json_format: bool = False,
        max_bytes: int = 10485760,  # 10 MB
        backup_count: int = 30,
    ):
        """
        Setup logging system
        
        Args:
            log_dir: Directory for log files
            console_level: Console logging level
            file_level: File logging level
            json_format: Use JSON formatting for logs
            max_bytes: Max size of log file before rotation (10 MB default)
            backup_count: Number of backup files to keep (30 default = 30 days at daily rotation)
        """
        # Create log directory
        Path(log_dir).mkdir(exist_ok=True)
        
        # Set root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)
        
        # Remove existing handlers
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, console_level))
        console_formatter = JSONFormatter() if json_format else logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)
        
        # File handler with rotation
        file_handler = logging.handlers.RotatingFileHandler(
            os.path.join(log_dir, "trading-system.log"),
            maxBytes=max_bytes,
            backupCount=backup_count,
        )
        file_handler.setLevel(getattr(logging, file_level))
        file_formatter = JSONFormatter() if json_format else logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)
        
        # Separate error log file
        error_handler = logging.handlers.RotatingFileHandler(
            os.path.join(log_dir, "trading-system-errors.log"),
            maxBytes=max_bytes,
            backupCount=backup_count,
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(file_formatter)
        root_logger.addHandler(error_handler)
        
        # Add context filter
        cls._context_filter = ContextFilter()
        root_logger.addFilter(cls._context_filter)
        
        root_logger.info("[LOG] Logging system initialized")
    
    @classmethod
    def get_logger(cls, name: str) -> logging.Logger:
        """Get logger for module"""
        if name not in cls._loggers:
            cls._loggers[name] = logging.getLogger(name)
        return cls._loggers[name]
    
    @classmethod
    def set_context(cls, **kwargs):
        """Set context for all loggers"""
        if cls._context_filter:
            cls._context_filter.set_context(**kwargs)
    
    @classmethod
    def clear_context(cls):
        """Clear context"""
        if cls._context_filter:
            cls._context_filter.clear_context()


def log_trade(func):
    """Decorator to log trade-related functions"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        logger = LoggerSetup.get_logger(func.__module__)
        try:
            logger.debug(f"[EXEC] Executing {func.__name__}")
            result = func(*args, **kwargs)
            logger.debug(f"[OK] {func.__name__} completed")
            return result
        except Exception as e:
            logger.error(f"[ERR] {func.__name__} failed: {str(e)}", exc_info=True)
            raise
    return wrapper


def log_performance(func):
    """Decorator to log function performance (execution time)"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        import time
        logger = LoggerSetup.get_logger(func.__module__)
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            duration_ms = (time.time() - start_time) * 1000
            logger.debug(f"[TIME] {func.__name__} completed in {duration_ms:.2f}ms")
            return result
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(f"[ERR] {func.__name__} failed after {duration_ms:.2f}ms: {str(e)}", exc_info=True)
            raise
    return wrapper


class AuditLogger:
    """Audit trail for critical events"""
    
    def __init__(self):
        self.logger = LoggerSetup.get_logger("audit")
    
    def log_trade_opened(self, account_id: str, symbol: str, volume: float, entry_price: float):
        """Log trade opening"""
        LoggerSetup.set_context(account_id=account_id, symbol=symbol)
        self.logger.info(f"[OPEN] Trade opened: {symbol} {volume} @ {entry_price}")
        LoggerSetup.clear_context()
    
    def log_trade_closed(self, account_id: str, symbol: str, pnl: float):
        """Log trade closing"""
        LoggerSetup.set_context(account_id=account_id, symbol=symbol)
        status = "[PROFIT]" if pnl > 0 else "[LOSS]"
        self.logger.info(f"{status} Trade closed: PnL {pnl:.2f}")
        LoggerSetup.clear_context()
    
    def log_stop_loss_triggered(self, account_id: str, symbol: str, pnl: float):
        """Log stop loss trigger"""
        LoggerSetup.set_context(account_id=account_id, symbol=symbol)
        self.logger.warning(f"[SL] Stop loss triggered: PnL {pnl:.2f}")
        LoggerSetup.clear_context()
    
    def log_take_profit_triggered(self, account_id: str, symbol: str, pnl: float):
        """Log take profit trigger"""
        LoggerSetup.set_context(account_id=account_id, symbol=symbol)
        self.logger.info(f"[TP] Take profit triggered: PnL {pnl:.2f}")
        LoggerSetup.clear_context()
    
    def log_risk_violation(self, account_id: str, violation_type: str, message: str):
        """Log risk violation"""
        LoggerSetup.set_context(account_id=account_id)
        self.logger.warning(f"[RISK] Risk violation [{violation_type}]: {message}")
        LoggerSetup.clear_context()
    
    def log_circuit_breaker_triggered(self, account_id: str, reason: str):
        """Log circuit breaker trigger"""
        LoggerSetup.set_context(account_id=account_id)
        self.logger.critical(f"[CB] Circuit breaker triggered: {reason}")
        LoggerSetup.clear_context()
    
    def log_kill_switch_engaged(self, account_id: str, reason: str, engaged_by: str):
        """Log kill switch engagement"""
        LoggerSetup.set_context(account_id=account_id)
        self.logger.critical(f"[KILL] Kill switch engaged by {engaged_by}: {reason}")
        LoggerSetup.clear_context()
    
    def log_signal_generated(self, account_id: str, symbol: str, signal_type: str, confidence: float):
        """Log signal generation"""
        LoggerSetup.set_context(account_id=account_id, symbol=symbol)
        self.logger.debug(f"📡 Signal generated [{signal_type}]: {confidence:.1%}")
        LoggerSetup.clear_context()
    
    def log_signal_rejected(self, account_id: str, symbol: str, reason: str):
        """Log signal rejection"""
        LoggerSetup.set_context(account_id=account_id, symbol=symbol)
        self.logger.debug(f"[REJECT] Signal rejected: {reason}")
        LoggerSetup.clear_context()
    
    def log_position_updated(self, account_id: str, symbol: str, pnl: float, drawdown: float):
        """Log position update"""
        LoggerSetup.set_context(account_id=account_id, symbol=symbol)
        self.logger.debug(f"📈 Position updated: PnL {pnl:.2f}, DD {drawdown:.2f}%")
        LoggerSetup.clear_context()


# Global audit logger
_audit_logger: Optional[AuditLogger] = None


def get_audit_logger() -> AuditLogger:
    """Get global audit logger"""
    global _audit_logger
    if _audit_logger is None:
        _audit_logger = AuditLogger()
    return _audit_logger
