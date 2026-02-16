"""
Session Filter - Trading hours validation
Ensures trading only occurs during London and New York sessions
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Tuple, Optional

logger = logging.getLogger(__name__)


class SessionFilter:
    """Validate trading sessions"""
    
    # Session times (UTC)
    LONDON_SESSION_START = 8  # 08:00 UTC
    LONDON_SESSION_END = 17   # 17:00 UTC
    
    NY_SESSION_START = 13     # 13:00 UTC (5am EST/6am EDT)
    NY_SESSION_END = 22       # 22:00 UTC (5pm EST/6pm EDT)
    
    @staticmethod
    def get_current_utc_time() -> datetime:
        """Get current UTC time"""
        return datetime.now(timezone.utc)
    
    @staticmethod
    def is_london_session(dt: Optional[datetime] = None) -> bool:
        """Check if current time is London session"""
        if dt is None:
            dt = SessionFilter.get_current_utc_time()
        
        hour = dt.hour
        # Monday-Friday only
        weekday = dt.weekday()  # 0=Monday, 4=Friday
        
        if weekday > 4:  # Saturday/Sunday
            return False
        
        return SessionFilter.LONDON_SESSION_START <= hour < SessionFilter.LONDON_SESSION_END
    
    @staticmethod
    def is_ny_session(dt: Optional[datetime] = None) -> bool:
        """Check if current time is New York session"""
        if dt is None:
            dt = SessionFilter.get_current_utc_time()
        
        hour = dt.hour
        weekday = dt.weekday()
        
        if weekday > 4:  # Saturday/Sunday
            return False
        
        return SessionFilter.NY_SESSION_START <= hour < SessionFilter.NY_SESSION_END
    
    @staticmethod
    def is_trading_hours(dt: Optional[datetime] = None) -> Tuple[bool, str]:
        """
        Check if current time is valid for trading
        Valid: London OR NY session
        
        Returns: (is_trading_hours, session_name)
        """
        if dt is None:
            dt = SessionFilter.get_current_utc_time()
        
        is_london = SessionFilter.is_london_session(dt)
        is_ny = SessionFilter.is_ny_session(dt)
        
        if is_london:
            return True, "LONDON"
        elif is_ny:
            return True, "NY"
        else:
            return False, "CLOSED"
    
    @staticmethod
    def get_next_session_start() -> datetime:
        """Get next trading session start time (UTC)"""
        now = SessionFilter.get_current_utc_time()
        current_hour = now.hour
        weekday = now.weekday()
        
        # Create a list of next session times
        next_sessions = []
        
        # London session tomorrow
        london_tomorrow = now.replace(hour=0, minute=0, second=0, microsecond=0)
        london_tomorrow += timedelta(days=1)
        london_tomorrow = london_tomorrow.replace(hour=SessionFilter.LONDON_SESSION_START)
        if london_tomorrow.weekday() < 5:  # If not weekend
            next_sessions.append(london_tomorrow)
        
        # NY session today
        ny_today = now.replace(hour=SessionFilter.NY_SESSION_START, minute=0, second=0, microsecond=0)
        if ny_today > now and weekday < 5:  # If still in future and not weekend
            next_sessions.append(ny_today)
        
        # London session today
        london_today = now.replace(hour=SessionFilter.LONDON_SESSION_START, minute=0, second=0, microsecond=0)
        if london_today > now and weekday < 5:
            next_sessions.append(london_today)
        
        # If no sessions found today, default to London tomorrow
        if not next_sessions:
            tomorrow = datetime.now(timezone.utc).replace(hour=SessionFilter.LONDON_SESSION_START, minute=0, second=0, microsecond=0)
            tomorrow += timedelta(days=1)
            while tomorrow.weekday() > 4:  # Skip weekends
                tomorrow += timedelta(days=1)
            next_sessions.append(tomorrow)
        
        return min(next_sessions)
    
    @staticmethod
    def get_session_time_remaining() -> Optional[timedelta]:
        """Get time remaining in current session"""
        now = SessionFilter.get_current_utc_time()
        is_trading, session = SessionFilter.is_trading_hours(now)
        
        if not is_trading:
            return None
        
        current_hour = now.hour
        
        if session == "LONDON":
            session_end = now.replace(hour=SessionFilter.LONDON_SESSION_END, minute=0, second=0, microsecond=0)
        else:  # NY
            session_end = now.replace(hour=SessionFilter.NY_SESSION_END, minute=0, second=0, microsecond=0)
        
        if session_end <= now:
            return None  # Session already ended
        
        return session_end - now
    
    @staticmethod
    def get_session_info() -> dict:
        """Get detailed session information"""
        now = SessionFilter.get_current_utc_time()
        is_trading, session = SessionFilter.is_trading_hours(now)
        time_remaining = SessionFilter.get_session_time_remaining()
        next_session_start = SessionFilter.get_next_session_start()
        
        # Time until next session
        if is_trading and time_remaining:
            time_until_next = time_remaining
        else:
            time_until_next = next_session_start - now
        
        return {
            'is_trading': is_trading,
            'current_session': session,
            'current_time_utc': now.isoformat(),
            'current_hour': now.hour,
            'time_remaining_in_session': str(time_remaining) if time_remaining else None,
            'next_session_start': next_session_start.isoformat(),
            'time_until_next_session': str(time_until_next),
            'london_hours': f"{SessionFilter.LONDON_SESSION_START:02d}:00-{SessionFilter.LONDON_SESSION_END:02d}:00 UTC",
            'ny_hours': f"{SessionFilter.NY_SESSION_START:02d}:00-{SessionFilter.NY_SESSION_END:02d}:00 UTC",
        }
    
    @staticmethod
    def format_session_status() -> str:
        """Get formatted session status for logging"""
        now = SessionFilter.get_current_utc_time()
        is_trading, session = SessionFilter.is_trading_hours(now)
        
        if is_trading:
            time_remaining = SessionFilter.get_session_time_remaining()
            if time_remaining:
                hours = time_remaining.total_seconds() // 3600
                minutes = (time_remaining.total_seconds() % 3600) // 60
                return f"[{session} Session] Trading OPEN ({hours:.0f}h {minutes:.0f}m remaining)"
        
        next_session = SessionFilter.get_next_session_start()
        hours_until = (next_session - now).total_seconds() / 3600
        
        if hours_until < 1:
            minutes_until = int(hours_until * 60)
            return f"[CLOSED] Markets open in {minutes_until} minutes"
        
        return f"[CLOSED] Markets open in {hours_until:.1f} hours"
