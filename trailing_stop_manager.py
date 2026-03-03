"""Trailing stop loss management."""

from typing import Dict, Any, Optional
from datetime import datetime
from logger import get_logger
from config import get_config


class Position:
    """Represents an open trading position."""
    
    def __init__(self, instrument: str, entry_price: float, contracts: int,
                side: str, entry_time: datetime):
        self.instrument = instrument
        self.entry_price = entry_price
        self.contracts = contracts
        self.side = side  # "CALL" or "PUT"
        self.entry_time = entry_time
        
        self.stop_loss = self._calculate_initial_sl()
        self.highest_price = entry_price
        self.current_price = entry_price
        self.pnl = 0.0
    
    def _calculate_initial_sl(self) -> float:
        """Calculate initial SL at 30% from entry."""
        config = get_config()
        sl_percent = config.trailing_stop.initial_sl_percent
        
        if self.side == "CALL":
            return self.entry_price * (1 - sl_percent)
        else:  # PUT
            return self.entry_price * (1 + sl_percent)
    
    def update_price(self, current_price: float) -> None:
        """Update current price and trailing SL."""
        self.current_price = current_price
        
        # Calculate P&L
        if self.side == "CALL":
            self.pnl = (current_price - self.entry_price) * self.contracts
        else:  # PUT
            self.pnl = (self.entry_price - current_price) * self.contracts
        
        # Update highest price
        if self.side == "CALL" and current_price > self.highest_price:
            self.highest_price = current_price
        elif self.side == "PUT" and current_price < self.highest_price:
            self.highest_price = current_price
    
    def get_profit_percent(self) -> float:
        """Get profit percentage from entry."""
        if self.entry_price == 0:
            return 0.0
        
        if self.side == "CALL":
            return ((self.current_price - self.entry_price) / self.entry_price) * 100
        else:  # PUT
            return ((self.entry_price - self.current_price) / self.entry_price) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert position to dictionary."""
        return {
            "instrument": self.instrument,
            "side": self.side,
            "entry_price": self.entry_price,
            "current_price": self.current_price,
            "contracts": self.contracts,
            "stop_loss": self.stop_loss,
            "pnl": self.pnl,
            "profit_percent": self.get_profit_percent(),
            "entry_time": self.entry_time,
        }


class TrailingStopManager:
    """Manages trailing stop losses for open positions."""
    
    def __init__(self):
        """Initialize trailing stop manager."""
        self.config = get_config()
        self.logger = get_logger()
        self.trailing_config = self.config.trailing_stop
        self.positions: Dict[str, Position] = {}
    
    def open_position(self, instrument: str, entry_price: float, contracts: int,
                     side: str, entry_time: datetime = None) -> str:
        """Open a new position."""
        if entry_time is None:
            entry_time = datetime.now()
        
        position_id = f"{instrument}_{entry_time.timestamp()}"
        position = Position(instrument, entry_price, contracts, side, entry_time)
        self.positions[position_id] = position
        
        self.logger.log_trade({
            "event": "position_opened",
            "position_id": position_id,
            "instrument": instrument,
            "side": side,
            "entry_price": entry_price,
            "contracts": contracts,
            "initial_sl": position.stop_loss,
        })
        
        return position_id
    
    def close_position(self, position_id: str) -> Optional[Dict[str, Any]]:
        """Close an open position."""
        if position_id not in self.positions:
            self.logger.warning(f"Position {position_id} not found")
            return None
        
        position = self.positions.pop(position_id)
        
        self.logger.log_trade({
            "event": "position_closed",
            "position_id": position_id,
            "instrument": position.instrument,
            "entry_price": position.entry_price,
            "exit_price": position.current_price,
            "pnl": position.pnl,
            "profit_percent": position.get_profit_percent(),
        })
        
        return position.to_dict()
    
    def update_position_price(self, position_id: str, current_price: float) -> Optional[Dict[str, Any]]:
        """Update position with current price and manage trailing SL."""
        if position_id not in self.positions:
            return None
        
        position = self.positions[position_id]
        position.update_price(current_price)
        
        # Check SL condition
        sl_hit = self._check_stop_loss_hit(position)
        
        # Update trailing SL based on profit level
        self._update_trailing_sl(position)
        
        return {
            "position_id": position_id,
            "current_price": current_price,
            "stop_loss": position.stop_loss,
            "pnl": position.pnl,
            "profit_percent": position.get_profit_percent(),
            "sl_hit": sl_hit,
        }
    
    def _check_stop_loss_hit(self, position: Position) -> bool:
        """Check if stop loss is triggered."""
        if position.side == "CALL":
            return position.current_price <= position.stop_loss
        else:  # PUT
            return position.current_price >= position.stop_loss
    
    def _update_trailing_sl(self, position: Position) -> None:
        """Update trailing SL based on profit percentage."""
        profit_percent = position.get_profit_percent()
        
        # Move to breakeven at 40% profit
        if profit_percent >= self.trailing_config.breakeven_at_percent * 100:
            if position.side == "CALL":
                position.stop_loss = max(position.stop_loss, position.entry_price)
            else:  # PUT
                position.stop_loss = min(position.stop_loss, position.entry_price)
        
        # Trail 20% from highest price
        trail_percent = self.trailing_config.trail_percent
        if position.side == "CALL":
            new_sl = position.highest_price * (1 - trail_percent)
            position.stop_loss = max(position.stop_loss, new_sl)
        else:  # PUT
            new_sl = position.highest_price * (1 + trail_percent)
            position.stop_loss = min(position.stop_loss, new_sl)
    
    def get_position(self, position_id: str) -> Optional[Dict[str, Any]]:
        """Get position details."""
        if position_id in self.positions:
            return self.positions[position_id].to_dict()
        return None
    
    def get_all_positions(self) -> Dict[str, Dict[str, Any]]:
        """Get all open positions."""
        return {
            pos_id: pos.to_dict()
            for pos_id, pos in self.positions.items()
        }
    
    def get_total_pnl(self) -> float:
        """Get total P&L from all positions."""
        return sum(pos.pnl for pos in self.positions.values())
    
    def close_all_positions(self) -> Dict[str, Dict[str, Any]]:
        """Close all open positions."""
        closed_positions = {}
        for position_id in list(self.positions.keys()):
            closed = self.close_position(position_id)
            if closed:
                closed_positions[position_id] = closed
        
        self.logger.info(f"Closed {len(closed_positions)} positions")
        return closed_positions


# Global trailing stop manager instance
_trailing_stop_manager: Optional[TrailingStopManager] = None


def get_trailing_stop_manager() -> TrailingStopManager:
    """Get or create global trailing stop manager instance."""
    global _trailing_stop_manager
    if _trailing_stop_manager is None:
        _trailing_stop_manager = TrailingStopManager()
    return _trailing_stop_manager
