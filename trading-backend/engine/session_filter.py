"""
Session Filter
Manages trading session restrictions and time-based filters
"""
from datetime import datetime
from enum import Enum


class TradingSession(Enum):
    """Trading sessions"""
    ASIAN = "asian"        # 23:00 - 08:00 GMT
    LONDON = "london"      # 08:00 - 17:00 GMT
    NY = "ny"              # 13:00 - 22:00 GMT
    US_PREMARKET = "us_premarket"  # 12:30 - 13:00 GMT


class SessionFilter:
    """Filters trades based on session"""
    
    @staticmethod
    def get_current_session(utc_hour: int) -> TradingSession:
        """Get current trading session"""
        if utc_hour >= 23 or utc_hour < 8:
            return TradingSession.ASIAN
        elif 8 <= utc_hour < 13:
            return TradingSession.LONDON
        elif 13 <= utc_hour < 23:
            return TradingSession.NY
        else:
            return TradingSession.LONDON
    
    @staticmethod
    def is_london_session(utc_time: datetime = None) -> bool:
        """Check if London session"""
        if utc_time is None:
            utc_time = datetime.utcnow()
        hour = utc_time.hour
        return 8 <= hour < 17
    
    @staticmethod
    def is_ny_session(utc_time: datetime = None) -> bool:
        """Check if NY session"""
        if utc_time is None:
            utc_time = datetime.utcnow()
        hour = utc_time.hour
        return 13 <= hour < 22
    
    @staticmethod
    def is_asian_session(utc_time: datetime = None) -> bool:
        """Check if Asian session"""
        if utc_time is None:
            utc_time = datetime.utcnow()
        hour = utc_time.hour
        return hour >= 23 or hour < 8
    
    @staticmethod
    def is_london_open(utc_time: datetime = None) -> bool:
        """Check if London just opened (8:00-8:30 GMT)"""
        if utc_time is None:
            utc_time = datetime.utcnow()
        hour = utc_time.hour
        minute = utc_time.minute
        return hour == 8 and minute < 30
    
    @staticmethod
    def is_ny_open(utc_time: datetime = None) -> bool:
        """Check if NY just opened (13:00-13:30 GMT)"""
        if utc_time is None:
            utc_time = datetime.utcnow()
        hour = utc_time.hour
        minute = utc_time.minute
        return hour == 13 and minute < 30
    
    @staticmethod
    def get_session_start_time(session: TradingSession) -> tuple:
        """Get session start time (hour, minute)"""
        times = {
            TradingSession.ASIAN: (23, 0),
            TradingSession.LONDON: (8, 0),
            TradingSession.NY: (13, 0),
            TradingSession.US_PREMARKET: (12, 30)
        }
        return times.get(session, (0, 0))
    
    @staticmethod
    def get_session_end_time(session: TradingSession) -> tuple:
        """Get session end time (hour, minute)"""
        times = {
            TradingSession.ASIAN: (8, 0),
            TradingSession.LONDON: (17, 0),
            TradingSession.NY: (22, 0),
            TradingSession.US_PREMARKET: (13, 0)
        }
        return times.get(session, (0, 0))
    
    @staticmethod
    def is_allowed_session(current_time: datetime, allowed_sessions: str) -> bool:
        """
        Check if current time is in allowed sessions
        allowed_sessions: comma-separated like "London,NY"
        """
        if not allowed_sessions:
            return True
        
        allowed = [s.strip().lower() for s in allowed_sessions.split(",")]
        current_session = SessionFilter.get_current_session(current_time.hour)
        
        return current_session.value in allowed
    
    @staticmethod
    def minutes_until_session_end(session: TradingSession, current_time: datetime = None) -> int:
        """Calculate minutes until session ends"""
        if current_time is None:
            current_time = datetime.utcnow()
        
        end_hour, end_minute = SessionFilter.get_session_end_time(session)
        
        # Convert to minutes since start of day
        current_minutes = current_time.hour * 60 + current_time.minute
        end_minutes = end_hour * 60 + end_minute
        
        if end_minutes < current_minutes:
            # Session ends next day
            end_minutes += 24 * 60
        
        return end_minutes - current_minutes
    
    @staticmethod
    def should_skip_london_open(skip_london: bool, current_time: datetime = None) -> bool:
        """Check if should skip London open"""
        if not skip_london:
            return False
        return SessionFilter.is_london_open(current_time)
    
    @staticmethod
    def should_skip_ny_open(skip_ny: bool, current_time: datetime = None) -> bool:
        """Check if should skip NY open"""
        if not skip_ny:
            return False
        return SessionFilter.is_ny_open(current_time)
