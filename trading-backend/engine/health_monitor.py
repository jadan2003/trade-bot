"""
Health Monitor & Heartbeat System
Server health, market conditions, and alert tracking
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Optional, List
from enum import Enum
import logging
import psutil

logger = logging.getLogger(__name__)


class HealthStatus(str, Enum):
    """Health status levels"""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    OFFLINE = "offline"


@dataclass
class HealthMetric:
    """Individual health metric"""
    name: str
    value: float
    unit: str
    threshold_warning: float
    threshold_critical: float
    status: HealthStatus = HealthStatus.HEALTHY
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def update_status(self):
        """Update status based on value"""
        if self.value >= self.threshold_critical:
            self.status = HealthStatus.CRITICAL
        elif self.value >= self.threshold_warning:
            self.status = HealthStatus.WARNING
        else:
            self.status = HealthStatus.HEALTHY


class SystemHealth:
    """Monitor system resource health"""
    
    def __init__(self):
        self.cpu_percent = 0.0
        self.memory_percent = 0.0
        self.disk_percent = 0.0
        self.last_update = datetime.utcnow()
    
    def update(self):
        """Update system metrics"""
        try:
            self.cpu_percent = psutil.cpu_percent(interval=0.1)
            self.memory_percent = psutil.virtual_memory().percent
            self.disk_percent = psutil.disk_usage('/').percent
            self.last_update = datetime.utcnow()
        except Exception as e:
            logger.error(f"Error updating system health: {e}")
    
    def get_status(self) -> HealthStatus:
        """Get overall system health"""
        if self.cpu_percent > 90 or self.memory_percent > 90 or self.disk_percent > 95:
            return HealthStatus.CRITICAL
        elif self.cpu_percent > 75 or self.memory_percent > 75 or self.disk_percent > 80:
            return HealthStatus.WARNING
        return HealthStatus.HEALTHY
    
    def get_metrics(self) -> Dict:
        """Get system metrics"""
        return {
            "cpu_percent": round(self.cpu_percent, 2),
            "memory_percent": round(self.memory_percent, 2),
            "disk_percent": round(self.disk_percent, 2),
            "status": self.get_status().value,
            "last_update": self.last_update.isoformat()
        }


class Heartbeat:
    """Server heartbeat monitor"""
    
    def __init__(self, interval_seconds: int = 30, timeout_seconds: int = 120):
        self.interval_seconds = interval_seconds
        self.timeout_seconds = timeout_seconds
        self.last_heartbeat = datetime.utcnow()
        self.heartbeat_count = 0
        self.missed_heartbeats = 0
        self.start_time = datetime.utcnow()
    
    def beat(self):
        """Record a heartbeat"""
        self.last_heartbeat = datetime.utcnow()
        self.heartbeat_count += 1
        self.missed_heartbeats = 0
    
    def is_alive(self) -> bool:
        """Check if server is still alive"""
        elapsed = (datetime.utcnow() - self.last_heartbeat).total_seconds()
        return elapsed < self.timeout_seconds
    
    def check_missed(self):
        """Check if heartbeat is missed"""
        elapsed = (datetime.utcnow() - self.last_heartbeat).total_seconds()
        if elapsed > self.interval_seconds:
            self.missed_heartbeats += 1
            return True
        return False
    
    def get_uptime(self) -> timedelta:
        """Get server uptime"""
        return datetime.utcnow() - self.start_time
    
    def get_status(self) -> Dict:
        """Get heartbeat status"""
        return {
            "is_alive": self.is_alive(),
            "heartbeat_count": self.heartbeat_count,
            "missed_heartbeats": self.missed_heartbeats,
            "last_heartbeat": self.last_heartbeat.isoformat(),
            "uptime_seconds": int(self.get_uptime().total_seconds()),
            "status": "healthy" if self.is_alive() else "offline"
        }


class BrokerConnectionMonitor:
    """Monitor broker connection health"""
    
    def __init__(self):
        self.is_connected = False
        self.last_connection_time: Optional[datetime] = None
        self.last_disconnection_time: Optional[datetime] = None
        self.disconnection_count = 0
        self.reconnection_attempts = 0
        self.last_error: Optional[str] = None
    
    def on_connect(self):
        """Called when broker connects"""
        self.is_connected = True
        self.last_connection_time = datetime.utcnow()
        self.reconnection_attempts = 0
        logger.info("[OK] Broker connected")
    
    def on_disconnect(self, error: str = ""):
        """Called when broker disconnects"""
        self.is_connected = False
        self.last_disconnection_time = datetime.utcnow()
        self.disconnection_count += 1
        self.last_error = error
        logger.warning(f"[WARN] Broker disconnected: {error}")
    
    def on_reconnection_attempt(self):
        """Called on reconnection attempt"""
        self.reconnection_attempts += 1
    
    def get_status(self) -> Dict:
        """Get broker connection status"""
        return {
            "is_connected": self.is_connected,
            "last_connection": self.last_connection_time.isoformat() if self.last_connection_time else None,
            "last_disconnection": self.last_disconnection_time.isoformat() if self.last_disconnection_time else None,
            "disconnection_count": self.disconnection_count,
            "reconnection_attempts": self.reconnection_attempts,
            "last_error": self.last_error
        }


class DatabaseConnectionMonitor:
    """Monitor database connection health"""
    
    def __init__(self):
        self.is_connected = False
        self.last_connection_time: Optional[datetime] = None
        self.query_count = 0
        self.error_count = 0
        self.last_error: Optional[str] = None
        self.avg_query_time_ms = 0.0
        self.slow_queries = 0
    
    def on_connect(self):
        """Called when database connects"""
        self.is_connected = True
        self.last_connection_time = datetime.utcnow()
        logger.info("[OK] Database connected")
    
    def on_disconnect(self, error: str = ""):
        """Called when database disconnects"""
        self.is_connected = False
        self.last_error = error
        logger.error(f"[ERR] Database disconnected: {error}")
    
    def record_query(self, duration_ms: float):
        """Record database query"""
        self.query_count += 1
        
        # Update average (simple exponential moving average)
        if self.avg_query_time_ms == 0:
            self.avg_query_time_ms = duration_ms
        else:
            self.avg_query_time_ms = (self.avg_query_time_ms * 0.9) + (duration_ms * 0.1)
        
        # Track slow queries (>1 second)
        if duration_ms > 1000:
            self.slow_queries += 1
            logger.warning(f"[SLOW] Slow query detected: {duration_ms:.0f}ms")
    
    def record_error(self, error: str = ""):
        """Record database error"""
        self.error_count += 1
        self.last_error = error
        logger.error(f"[ERR] Database error: {error}")
    
    def get_status(self) -> Dict:
        """Get database status"""
        return {
            "is_connected": self.is_connected,
            "last_connection": self.last_connection_time.isoformat() if self.last_connection_time else None,
            "query_count": self.query_count,
            "error_count": self.error_count,
            "avg_query_time_ms": round(self.avg_query_time_ms, 2),
            "slow_queries": self.slow_queries,
            "last_error": self.last_error
        }


class HealthMonitor:
    """Central health monitoring system"""
    
    def __init__(self):
        self.system_health = SystemHealth()
        self.heartbeat = Heartbeat()
        self.broker_monitor = BrokerConnectionMonitor()
        self.database_monitor = DatabaseConnectionMonitor()
        self.metrics_history: List[Dict] = []
        self.max_history = 1000
        self.startup_time = datetime.utcnow()
        
        logger.info("[INIT] Health Monitor initialized")
    
    def beat(self):
        """Record a heartbeat"""
        self.heartbeat.beat()
        self.system_health.update()
    
    def get_overall_status(self) -> HealthStatus:
        """Get overall system health"""
        statuses = [
            self.system_health.get_status(),
            HealthStatus.OFFLINE if not self.heartbeat.is_alive() else HealthStatus.HEALTHY,
            HealthStatus.OFFLINE if not self.broker_monitor.is_connected else HealthStatus.HEALTHY,
            HealthStatus.OFFLINE if not self.database_monitor.is_connected else HealthStatus.HEALTHY,
        ]
        
        if HealthStatus.CRITICAL in statuses:
            return HealthStatus.CRITICAL
        elif HealthStatus.WARNING in statuses:
            return HealthStatus.WARNING
        elif HealthStatus.OFFLINE in statuses:
            return HealthStatus.OFFLINE
        
        return HealthStatus.HEALTHY
    
    def get_health_report(self) -> Dict:
        """Get complete health report"""
        report = {
            "timestamp": datetime.utcnow().isoformat(),
            "overall_status": self.get_overall_status().value,
            "system": self.system_health.get_metrics(),
            "heartbeat": self.heartbeat.get_status(),
            "broker": self.broker_monitor.get_status(),
            "database": self.database_monitor.get_status(),
            "services": {
                "system": self.system_health.get_status().value,
                "server": "online" if self.heartbeat.is_alive() else "offline",
                "broker": "connected" if self.broker_monitor.is_connected else "disconnected",
                "database": "connected" if self.database_monitor.is_connected else "disconnected"
            }
        }
        
        # Store in history
        self.metrics_history.append(report)
        if len(self.metrics_history) > self.max_history:
            self.metrics_history.pop(0)
        
        return report
    
    def get_metrics_history(self, limit: int = 100) -> List[Dict]:
        """Get recent metrics history"""
        return self.metrics_history[-limit:]
    
    def should_alert(self) -> tuple[bool, str]:
        """Check if alert should be triggered"""
        status = self.get_overall_status()
        
        if status == HealthStatus.CRITICAL:
            return True, "System health CRITICAL"
        elif status == HealthStatus.OFFLINE:
            return True, "System components OFFLINE"
        
        # Check specific conditions
        if self.broker_monitor.disconnection_count > 3:
            return True, f"Broker disconnected {self.broker_monitor.disconnection_count} times"
        
        if self.database_monitor.slow_queries > 10:
            return True, f"Too many slow database queries: {self.database_monitor.slow_queries}"
        
        if self.system_health.get_status() == HealthStatus.CRITICAL:
            return True, f"System resources critical: CPU {self.system_health.cpu_percent:.1f}%, Memory {self.system_health.memory_percent:.1f}%"
        
        return False, ""


# Global health monitor instance
_health_monitor: Optional[HealthMonitor] = None


def get_health_monitor() -> HealthMonitor:
    """Get or create global health monitor"""
    global _health_monitor
    if _health_monitor is None:
        _health_monitor = HealthMonitor()
    return _health_monitor
