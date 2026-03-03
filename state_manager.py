"""State management for trading system."""

import json
from typing import Dict, Any, Optional
from datetime import datetime
from pathlib import Path
from logger import get_logger


class StateManager:
    """Manages system state persistence."""
    
    def __init__(self, state_file: str = "trading_state.json"):
        """Initialize state manager."""
        self.logger = get_logger()
        self.state_file = Path(state_file)
        self.state: Dict[str, Any] = {}
        
        self._load_state()
    
    def _load_state(self) -> None:
        """Load state from file."""
        try:
            if self.state_file.exists():
                with open(self.state_file, 'r') as f:
                    self.state = json.load(f)
                self.logger.info("State loaded from file")
            else:
                self.state = self._initialize_state()
        
        except Exception as e:
            self.logger.error(f"Error loading state: {str(e)}")
            self.state = self._initialize_state()
    
    def _initialize_state(self) -> Dict[str, Any]:
        """Initialize empty state."""
        return {
            "last_update": datetime.now().isoformat(),
            "trades": [],
            "positions": {},
            "orders": {},
            "daily_pnl": 0.0,
        }
    
    def _save_state(self) -> None:
        """Save state to file."""
        try:
            self.state["last_update"] = datetime.now().isoformat()
            
            with open(self.state_file, 'w') as f:
                json.dump(self.state, f, indent=2, default=str)
            
            self.logger.debug("State saved to file")
        
        except Exception as e:
            self.logger.error(f"Error saving state: {str(e)}")
    
    def set(self, key: str, value: Any) -> None:
        """Set state value."""
        self.state[key] = value
        self._save_state()
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get state value."""
        return self.state.get(key, default)
    
    def update(self, data: Dict[str, Any]) -> None:
        """Update multiple state values."""
        self.state.update(data)
        self._save_state()
    
    def add_trade(self, trade: Dict[str, Any]) -> None:
        """Add trade to state."""
        if "trades" not in self.state:
            self.state["trades"] = []
        
        self.state["trades"].append(trade)
        self._save_state()
    
    def get_trades(self) -> list:
        """Get all trades."""
        return self.state.get("trades", [])
    
    def reset_daily_state(self) -> None:
        """Reset daily tracking in state."""
        self.state["daily_pnl"] = 0.0
        self.state["trades"] = []
        self.state["positions"] = {}
        self._save_state()
        self.logger.info("Daily state reset")
    
    def clear(self) -> None:
        """Clear all state."""
        self.state = self._initialize_state()
        self._save_state()
        self.logger.info("State cleared")


# Global state manager instance
_state_manager: Optional[StateManager] = None


def get_state_manager(state_file: str = "trading_state.json") -> StateManager:
    """Get or create global state manager instance."""
    global _state_manager
    if _state_manager is None:
        _state_manager = StateManager(state_file)
    return _state_manager
