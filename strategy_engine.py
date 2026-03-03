"""Strategy engine for trade signal generation."""

from typing import Dict, Any, Optional, List
from datetime import datetime, time
from pytz import timezone
from logger import get_logger
from config import get_config
from indicator_engine import get_indicator_engine
from volatility_filter import get_volatility_filter
from macro_filter import get_macro_filter
from risk_manager import get_risk_manager


class StrategyEngine:
    """Generates trading signals based on Opening Range Breakout strategy."""
    
    def __init__(self):
        """Initialize strategy engine."""
        self.config = get_config()
        self.logger = get_logger()
        self.indicator_engine = get_indicator_engine()
        self.volatility_filter = get_volatility_filter()
        self.macro_filter = get_macro_filter()
        self.risk_manager = get_risk_manager()
        self.strategy_config = self.config.strategy
        
        # ORB tracking
        self.orb_high: Optional[float] = None
        self.orb_low: Optional[float] = None
        self.orb_formed = False
        self.ist = timezone('Asia/Kolkata')
    
    def set_orb(self, high: float, low: float) -> None:
        """Set opening range high and low."""
        self.orb_high = high
        self.orb_low = low
        self.orb_formed = True
        self.logger.info(f"ORB formed - High: {high}, Low: {low}")
    
    def check_entry_conditions(self, spot_price: float, option_price: float,
                              vix: float, indicators: Dict[str, Any]) -> Dict[str, Any]:
        """Check all entry conditions for a trade."""
        
        # Get filters
        volatility_check = self.volatility_filter.check_volatility_filters(
            vix, indicators.get("atr"), indicators.get("atr_mean")
        )
        macro_check = self.macro_filter.check_macro_events()
        risk_check = self.risk_manager.can_trade()
        
        # Prepare response
        result = {
            "volatility_ok": volatility_check["passed"],
            "macro_ok": not macro_check["is_blocked"],
            "risk_ok": risk_check["can_trade"],
            "filters": {
                "volatility": volatility_check,
                "macro": macro_check,
                "risk": risk_check,
            }
        }
        
        if not all([
            volatility_check["passed"],
            not macro_check["is_blocked"],
            risk_check["can_trade"]
        ]):
            result["signal"] = "NO_ENTRY"
            result["reason"] = "Filters not passed"
            return result
        
        # Entry logic
        signal = self._generate_signal(spot_price, option_price, indicators)
        result["signal"] = signal
        
        return result
    
    def _generate_signal(self, spot_price: float, option_price: float,
                        indicators: Dict[str, Any]) -> str:
        """Generate trading signal based on strategy rules."""
        
        current_time = datetime.now(self.ist).time()
        
        # No entry after 2:45 PM
        if current_time > self.strategy_config.no_entry_after:
            return "NO_ENTRY"
        
        # Check ORB formation
        if not self.orb_formed or self.orb_high is None or self.orb_low is None:
            return "ORB_NOT_FORMED"
        
        ema5 = indicators.get("ema_5")
        ema20 = indicators.get("ema_20")
        vwap = indicators.get("vwap")
        
        if None in [ema5, ema20, vwap]:
            return "INSUFFICIENT_DATA"
        
        # CALL signal
        if (spot_price > vwap and
            ema5 > ema20 and
            spot_price > self.orb_high):
            return "BUY_CALL"
        
        # PUT signal
        if (spot_price < vwap and
            ema5 < ema20 and
            spot_price < self.orb_low):
            return "BUY_PUT"
        
        return "NO_SIGNAL"
    
    def should_exit(self) -> Dict[str, Any]:
        """Check if positions should be force exited."""
        current_time = datetime.now(self.ist).time()
        
        result = {
            "should_exit": False,
            "reason": None,
            "current_time": str(current_time),
        }
        
        # Force exit at 3:10 PM
        if current_time >= self.strategy_config.force_exit_time:
            result["should_exit"] = True
            result["reason"] = "Force exit time reached"
            return result
        
        # Check risk manager
        risk_status = self.risk_manager.can_trade()
        if not risk_status["can_trade"]:
            result["should_exit"] = True
            result["reason"] = risk_status.get("reason")
            return result
        
        return result
    
    def calculate_stop_loss(self, entry_price: float, side: str) -> float:
        """Calculate stop loss for entry."""
        config = self.config.trailing_stop
        sl_percent = config.initial_sl_percent
        
        if side == "CALL":
            return entry_price * (1 - sl_percent)
        else:  # PUT
            return entry_price * (1 + sl_percent)
    
    def get_strategy_status(self) -> Dict[str, Any]:
        """Get current strategy status."""
        current_time = datetime.now(self.ist).time()
        
        return {
            "orb_formed": self.orb_formed,
            "orb_high": self.orb_high,
            "orb_low": self.orb_low,
            "current_time": str(current_time),
            "trading_stopped": current_time > self.strategy_config.no_entry_after,
            "force_exit_time": str(self.strategy_config.force_exit_time),
            "market_close_time": str(self.strategy_config.market_close_time),
        }


# Global strategy engine instance
_strategy_engine: Optional[StrategyEngine] = None


def get_strategy_engine() -> StrategyEngine:
    """Get or create global strategy engine instance."""
    global _strategy_engine
    if _strategy_engine is None:
        _strategy_engine = StrategyEngine()
    return _strategy_engine
