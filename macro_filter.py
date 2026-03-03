"""Macro event filter for trading suspend periods."""

from typing import Dict, Any
from datetime import datetime
from pytz import timezone
from logger import get_logger
from config import get_config


class MacroFilter:
    """Manages macro event-based trading suspension."""
    
    def __init__(self):
        """Initialize macro filter."""
        self.config = get_config()
        self.logger = get_logger()
        self.filter_config = self.config.macro_filter
        self.ist = timezone('Asia/Kolkata')
    
    def check_rbi_policy_dates(self, current_date: str = None) -> Dict[str, Any]:
        """Check if current date is an RBI policy date."""
        if not self.filter_config.enabled:
            return {
                "is_blocked": False,
                "reason": "Macro filter disabled",
            }
        
        if current_date is None:
            current_date = datetime.now(self.ist).strftime("%Y-%m-%d")
        
        is_blocked = current_date in self.filter_config.rbi_policy_dates
        
        return {
            "is_blocked": is_blocked,
            "current_date": current_date,
            "rbi_policy_dates": self.filter_config.rbi_policy_dates,
            "reason": "RBI policy date - trading blocked" if is_blocked else "No RBI policy event",
        }
    
    def check_macro_events(self, current_date: str = None) -> Dict[str, Any]:
        """Check all macro event filters."""
        rbi_result = self.check_rbi_policy_dates(current_date)
        
        return {
            "is_blocked": rbi_result["is_blocked"],
            "rbi_policy": rbi_result,
        }


# Global macro filter instance
_macro_filter: MacroFilter = None


def get_macro_filter() -> MacroFilter:
    """Get or create global macro filter instance."""
    global _macro_filter
    if _macro_filter is None:
        _macro_filter = MacroFilter()
    return _macro_filter
