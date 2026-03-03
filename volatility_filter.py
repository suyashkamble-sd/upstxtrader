"""Volatility filter for trading signals."""

from typing import Optional, Dict, Any
from logger import get_logger
from config import get_config


class VolatilityFilter:
    """Manages volatility-based trading filters."""
    
    def __init__(self):
        """Initialize volatility filter."""
        self.config = get_config()
        self.logger = get_logger()
        self.filter_config = self.config.volatility_filter
    
    def check_atr_filter(self, atr: Optional[float], atr_mean: Optional[float]) -> Dict[str, Any]:
        """Check if current ATR passes filter."""
        result = {
            "passed": True,
            "reason": "ATR filter passed",
            "atr": atr,
            "atr_mean": atr_mean,
        }
        
        if not self.filter_config.atr_min_threshold:
            return result
        
        if atr is None or atr_mean is None:
            result["passed"] = False
            result["reason"] = "Insufficient data for ATR check"
            return result
        
        if atr < atr_mean:
            result["passed"] = False
            result["reason"] = f"ATR ({atr:.2f}) < ATR Mean ({atr_mean:.2f})"
            return result
        
        return result
    
    def check_vix_filter(self, vix: float) -> Dict[str, Any]:
        """Check if VIX is within acceptable range."""
        result = {
            "passed": True,
            "reason": "VIX filter passed",
            "vix": vix,
            "vix_min": self.filter_config.vix_min,
            "vix_max": self.filter_config.vix_max,
        }
        
        if vix > self.filter_config.vix_max:
            result["passed"] = False
            result["reason"] = f"VIX ({vix:.2f}) > Max ({self.filter_config.vix_max:.2f})"
            return result
        
        if vix < self.filter_config.vix_min:
            result["passed"] = False
            result["reason"] = f"VIX ({vix:.2f}) < Min ({self.filter_config.vix_min:.2f})"
            return result
        
        return result
    
    def check_volatility_filters(self, vix: float, atr: Optional[float],
                                atr_mean: Optional[float]) -> Dict[str, Any]:
        """Check all volatility filters."""
        vix_result = self.check_vix_filter(vix)
        atr_result = self.check_atr_filter(atr, atr_mean)
        
        all_passed = vix_result["passed"] and atr_result["passed"]
        
        return {
            "passed": all_passed,
            "vix": vix_result,
            "atr": atr_result,
        }


# Global volatility filter instance
_volatility_filter: Optional[VolatilityFilter] = None


def get_volatility_filter() -> VolatilityFilter:
    """Get or create global volatility filter instance."""
    global _volatility_filter
    if _volatility_filter is None:
        _volatility_filter = VolatilityFilter()
    return _volatility_filter
