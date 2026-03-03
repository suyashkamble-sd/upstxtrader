"""Order management and execution."""

from typing import Dict, Any, Optional
from datetime import datetime
from enum import Enum
import requests
from logger import get_logger
from config import get_config
from auth import get_auth


class OrderStatus(Enum):
    """Order status enumeration."""
    PENDING = "pending"
    ACCEPTED = "accepted"
    FILLED = "filled"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    ERROR = "error"


class Order:
    """Represents a trading order."""
    
    def __init__(self, instrument: str, quantity: int, price: float,
                side: str, order_type: str = "MARKET"):
        self.instrument = instrument
        self.quantity = quantity
        self.price = price
        self.side = side  # BUY or SELL
        self.order_type = order_type
        self.timestamp = datetime.now()
        
        self.order_id: Optional[str] = None
        self.status = OrderStatus.PENDING
        self.filled_qty = 0
        self.avg_price = 0.0
        self.error_message: Optional[str] = None
        self.response: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert order to dictionary."""
        return {
            "instrument": self.instrument,
            "quantity": self.quantity,
            "price": self.price,
            "side": self.side,
            "order_type": self.order_type,
            "order_id": self.order_id,
            "status": self.status.value,
            "filled_qty": self.filled_qty,
            "avg_price": self.avg_price,
            "timestamp": str(self.timestamp),
        }


class OrderManager:
    """Manages order placement and tracking."""
    
    def __init__(self):
        """Initialize order manager."""
        self.config = get_config()
        self.logger = get_logger()
        self.auth = get_auth()
        
        self.orders: Dict[str, Order] = {}
        self.order_counter = 0
        self._retry_limit = 3
        self._timeout = 10
    
    def place_order(self, instrument: str, quantity: int, price: float,
                   side: str, order_type: str = "MARKET") -> Dict[str, Any]:
        """Place an order."""
        try:
            order = Order(instrument, quantity, price, side, order_type)
            
            # In live trading, send to Upstox API
            if self.config.mode.value == "live":
                result = self._place_order_api(order)
                if not result["success"]:
                    order.status = OrderStatus.REJECTED
                    order.error_message = result.get("error")
                    return result
                
                order.order_id = result.get("order_id")
                order.status = OrderStatus.ACCEPTED
            else:
                # For backtest/paper trading
                order.order_id = f"SIM_{self.order_counter}"
                order.status = OrderStatus.FILLED
                order.filled_qty = quantity
                order.avg_price = price
            
            self.order_counter += 1
            self.orders[order.order_id] = order
            
            self.logger.log_trade({
                "event": "order_placed",
                "order_id": order.order_id,
                "instrument": instrument,
                "side": side,
                "quantity": quantity,
                "price": price,
                "status": order.status.value,
            })
            
            return {
                "success": True,
                "order_id": order.order_id,
                "status": order.status.value,
            }
        
        except Exception as e:
            self.logger.error(f"Error placing order: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def _place_order_api(self, order: Order) -> Dict[str, Any]:
        """Place order via Upstox API."""
        try:
            url = f"{self.auth.config.base_url}/order/place"
            
            payload = {
                "quantity": order.quantity,
                "price": order.price,
                "product": "MIS",  # Intraday
                "order_type": order.order_type,
                "validity": "DAY",
                "variety": "REGULAR",
                "tag": "Trading",
                "instrument_token": order.instrument,
                "transaction_type": order.side,
            }
            
            headers = self.auth.get_auth_headers()
            
            response = requests.post(
                url,
                json=payload,
                headers=headers,
                timeout=self._timeout
            )
            response.raise_for_status()
            
            data = response.json()
            
            if data.get("status") == "success":
                return {
                    "success": True,
                    "order_id": data.get("data", {}).get("order_id"),
                }
            else:
                return {
                    "success": False,
                    "error": data.get("message", "Unknown error"),
                }
        
        except requests.RequestException as e:
            self.logger.error(f"API error placing order: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def modify_stop_loss(self, order_id: str, new_sl: float) -> Dict[str, Any]:
        """Modify stop loss for an order."""
        try:
            if order_id not in self.orders:
                return {
                    "success": False,
                    "error": f"Order {order_id} not found",
                }
            
            order = self.orders[order_id]
            
            if self.config.mode.value == "live":
                result = self._modify_sl_api(order_id, new_sl)
                if not result["success"]:
                    return result
            
            self.logger.log_trade({
                "event": "sl_modified",
                "order_id": order_id,
                "new_sl": new_sl,
                "old_price": order.price,
            })
            
            return {"success": True}
        
        except Exception as e:
            self.logger.error(f"Error modifying SL: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def _modify_sl_api(self, order_id: str, new_sl: float) -> Dict[str, Any]:
        """Modify SL via Upstox API."""
        try:
            url = f"{self.auth.config.base_url}/order/modify/{order_id}"
            
            payload = {
                "price": new_sl,
                "quantity": self.orders[order_id].quantity,
                "validity": "DAY",
                "order_type": "LIMIT",
            }
            
            headers = self.auth.get_auth_headers()
            
            response = requests.put(
                url,
                json=payload,
                headers=headers,
                timeout=self._timeout
            )
            response.raise_for_status()
            
            data = response.json()
            
            return {
                "success": data.get("status") == "success",
                "error": data.get("message") if data.get("status") != "success" else None,
            }
        
        except Exception as e:
            self.logger.error(f"API error modifying SL: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def cancel_order(self, order_id: str) -> Dict[str, Any]:
        """Cancel an open order."""
        try:
            if order_id not in self.orders:
                return {
                    "success": False,
                    "error": f"Order {order_id} not found",
                }
            
            order = self.orders[order_id]
            
            if self.config.mode.value == "live":
                result = self._cancel_order_api(order_id)
                if not result["success"]:
                    return result
            
            order.status = OrderStatus.CANCELLED
            
            self.logger.log_trade({
                "event": "order_cancelled",
                "order_id": order_id,
                "instrument": order.instrument,
            })
            
            return {"success": True}
        
        except Exception as e:
            self.logger.error(f"Error cancelling order: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def _cancel_order_api(self, order_id: str) -> Dict[str, Any]:
        """Cancel order via Upstox API."""
        try:
            url = f"{self.auth.config.base_url}/order/cancel/{order_id}"
            headers = self.auth.get_auth_headers()
            
            response = requests.delete(
                url,
                headers=headers,
                timeout=self._timeout
            )
            response.raise_for_status()
            
            data = response.json()
            
            return {
                "success": data.get("status") == "success",
                "error": data.get("message") if data.get("status") != "success" else None,
            }
        
        except Exception as e:
            self.logger.error(f"API error cancelling order: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def get_order(self, order_id: str) -> Optional[Dict[str, Any]]:
        """Get order details."""
        if order_id in self.orders:
            return self.orders[order_id].to_dict()
        return None
    
    def get_all_orders(self) -> Dict[str, Dict[str, Any]]:
        """Get all orders."""
        return {
            order_id: order.to_dict()
            for order_id, order in self.orders.items()
        }


# Global order manager instance
_order_manager: Optional[OrderManager] = None


def get_order_manager() -> OrderManager:
    """Get or create global order manager instance."""
    global _order_manager
    if _order_manager is None:
        _order_manager = OrderManager()
    return _order_manager
