"""Risk management module for capital preservation."""

from typing import Dict, Any, Optional
from logger import get_logger
from config import get_config


class RiskManager:
    """Manages risk parameters and position sizing."""
    
    def __init__(self):
        """Initialize risk manager."""
        self.config = get_config()
        self.logger = get_logger()
        self.risk_config = self.config.risk
        
        # State tracking
        self.daily_loss: float = 0.0
        self.total_trades: int = 0
        self.consecutive_losses: int = 0
        self.kill_switch_active: bool = False
        self.trades_today: int = 0
    
    def reset_daily_state(self) -> None:
        """Reset daily tracking variables."""
        self.daily_loss = 0.0
        self.total_trades = 0
        self.consecutive_losses = 0
        self.kill_switch_active = False
        self.trades_today = 0
        self.logger.info("Daily risk state reset")
    
    def calculate_position_size(self, entry_price: float, stop_loss_price: float,
                               instrument: str = "NIFTY") -> Dict[str, Any]:
        """Calculate position size based on risk per trade."""
        try:
            # Risk amount
            risk_amount = self.risk_config.capital * self.risk_config.risk_per_trade
            
            # SL distance
            sl_distance = abs(entry_price - stop_loss_price)
            
            if sl_distance == 0:
                return {
                    "success": False,
                    "reason": "Invalid stop loss distance",
                }
            
            # Lot size
            lot_size = self.risk_config.capital // (entry_price * 100)  # Approximate
            
            # Calculate contracts
            contracts = max(1, int(risk_amount / sl_distance))
            
            return {
                "success": True,
                "risk_amount": risk_amount,
                "sl_distance": sl_distance,
                "contracts": contracts,
                "entry_price": entry_price,
                "stop_loss": stop_loss_price,
            }
        
        except Exception as e:
            self.logger.error(f"Error calculating position size: {str(e)}")
            return {
                "success": False,
                "reason": str(e),
            }
    
    def check_daily_loss_limit(self, loss: float) -> Dict[str, Any]:
        """Check if daily loss exceeds limit."""
        new_daily_loss = self.daily_loss + loss
        
        result = {
            "passed": True,
            "current_daily_loss": self.daily_loss,
            "loss_this_trade": loss,
            "total_daily_loss": new_daily_loss,
            "max_daily_loss": self.risk_config.max_daily_loss,
            "remaining_capital": self.risk_config.capital - new_daily_loss,
        }
        
        if new_daily_loss > self.risk_config.max_daily_loss:
            result["passed"] = False
            result["reason"] = f"Daily loss limit ({self.risk_config.max_daily_loss}) exceeded"
            self.kill_switch_active = True
        else:
            result["reason"] = "Daily loss limit check passed"
        
        return result
    
    def check_trade_limit(self) -> Dict[str, Any]:
        """Check if daily trade limit exceeded."""
        result = {
            "passed": True,
            "trades_today": self.trades_today,
            "max_trades": self.risk_config.max_trades_per_day,
            "reason": "Trade limit check passed",
        }
        
        if self.trades_today >= self.risk_config.max_trades_per_day:
            result["passed"] = False
            result["reason"] = f"Daily trade limit ({self.risk_config.max_trades_per_day}) reached"
        
        return result
    
    def check_consecutive_losses(self, is_loss: bool) -> Dict[str, Any]:
        """Check consecutive loss limit."""
        if is_loss:
            self.consecutive_losses += 1
        else:
            self.consecutive_losses = 0
        
        result = {
            "consecutive_losses": self.consecutive_losses,
            "limit": self.risk_config.consecutive_loss_limit,
            "kill_switch_active": self.kill_switch_active,
        }
        
        if self.consecutive_losses >= self.risk_config.consecutive_loss_limit:
            self.kill_switch_active = True
            result["reason"] = f"Consecutive loss limit ({self.risk_config.consecutive_loss_limit}) reached"
            result["kill_switch_activated"] = True
        else:
            result["reason"] = "Consecutive loss check passed"
        
        return result
    
    def record_trade_loss(self, loss_amount: float) -> None:
        """Record a losing trade."""
        self.daily_loss += loss_amount
        self.trades_today += 1
        self.logger.log_risk_check({
            "event": "trade_loss_recorded",
            "loss": loss_amount,
            "daily_loss": self.daily_loss,
            "trades_today": self.trades_today,
        })
    
    def record_trade_win(self, profit_amount: float) -> None:
        """Record a winning trade."""
        self.consecutive_losses = 0
        self.trades_today += 1
        self.logger.log_risk_check({
            "event": "trade_win_recorded",
            "profit": profit_amount,
            "daily_loss": self.daily_loss,
            "trades_today": self.trades_today,
        })
    
    def can_trade(self) -> Dict[str, Any]:
        """Check if trading is allowed."""
        result = {
            "can_trade": True,
            "checks": {
                "kill_switch": not self.kill_switch_active,
                "daily_loss": self.daily_loss <= self.risk_config.max_daily_loss,
                "trade_limit": self.trades_today < self.risk_config.max_trades_per_day,
            },
        }
        
        if self.kill_switch_active:
            result["can_trade"] = False
            result["reason"] = "Kill switch is active"
        elif self.daily_loss > self.risk_config.max_daily_loss:
            result["can_trade"] = False
            result["reason"] = "Daily loss limit exceeded"
        elif self.trades_today >= self.risk_config.max_trades_per_day:
            result["can_trade"] = False
            result["reason"] = "Daily trade limit reached"
        else:
            result["reason"] = "All risk checks passed"
        
        return result
    
    def get_status(self) -> Dict[str, Any]:
        """Get current risk status."""
        return {
            "daily_loss": self.daily_loss,
            "max_daily_loss": self.risk_config.max_daily_loss,
            "daily_loss_remaining": self.risk_config.max_daily_loss - self.daily_loss,
            "trades_today": self.trades_today,
            "max_trades": self.risk_config.max_trades_per_day,
            "consecutive_losses": self.consecutive_losses,
            "consecutive_loss_limit": self.risk_config.consecutive_loss_limit,
            "kill_switch_active": self.kill_switch_active,
            "capital": self.risk_config.capital,
        }


# Global risk manager instance
_risk_manager: Optional[RiskManager] = None


def get_risk_manager() -> RiskManager:
    """Get or create global risk manager instance."""
    global _risk_manager
    if _risk_manager is None:
        _risk_manager = RiskManager()
    return _risk_manager
