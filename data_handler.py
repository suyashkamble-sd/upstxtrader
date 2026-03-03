"""Market data handler with WebSocket connectivity and OHLC candle building."""

import json
import time
import threading
from typing import Optional, Dict, List, Any, Callable
from datetime import datetime, timedelta
from collections import defaultdict
import pandas as pd
import websocket
import requests
from pytz import timezone
from logger import get_logger
from config import get_config, MarketConfig
from auth import get_auth


class Candle:
    """Represents a single candlestick."""
    
    def __init__(self, timestamp: datetime, open_price: float):
        self.timestamp = timestamp
        self.open = open_price
        self.high = open_price
        self.low = open_price
        self.close = open_price
        self.volume = 0
        self.vwap = open_price
    
    def update(self, price: float, volume: int) -> None:
        """Update candle with new tick."""
        self.high = max(self.high, price)
        self.low = min(self.low, price)
        self.close = price
        self.volume += volume
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert candle to dictionary."""
        return {
            "timestamp": self.timestamp,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "vwap": self.vwap,
        }


class DataHandler:
    """Handles market data collection, WebSocket connectivity, and candle building."""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize data handler."""
        self.config = get_config()
        self.market_config = self.config.market
        self.logger = get_logger()
        self.auth = get_auth()
        
        # Data storage
        self.ticks: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.candles: Dict[str, List[Candle]] = defaultdict(list)
        self.current_candle: Dict[str, Candle] = {}
        self.market_data: Dict[str, Dict[str, Any]] = {}
        self.vix_price: float = 0.0
        self.spot_price: float = 0.0
        
        # WebSocket
        self.ws: Optional[websocket.WebSocketApp] = None
        self.ws_thread: Optional[threading.Thread] = None
        self._shutdown = False
        self._reconnect_delay = 1
        self._max_reconnect_delay = 60
        
        # Callbacks
        self.on_tick_callbacks: List[Callable] = []
        self.on_candle_callbacks: List[Callable] = []
        
        # Timezone
        self.ist = timezone('Asia/Kolkata')
    
    def register_tick_callback(self, callback: Callable) -> None:
        """Register callback for tick events."""
        self.on_tick_callbacks.append(callback)
    
    def register_candle_callback(self, callback: Callable) -> None:
        """Register callback for candle completion."""
        self.on_candle_callbacks.append(callback)
    
    def connect_websocket(self, instruments: List[str]) -> bool:
        """Start WebSocket connection for market data."""
        try:
            self.logger.info(f"Connecting to Upstox WebSocket for {len(instruments)} instruments")
            
            self.ws = websocket.WebSocketApp(
                self.market_config.websocket_url,
                on_open=lambda ws: self._on_ws_open(ws, instruments),
                on_message=self._on_ws_message,
                on_error=self._on_ws_error,
                on_close=self._on_ws_close,
            )
            
            self.ws_thread = threading.Thread(
                target=self.ws.run_forever,
                daemon=True
            )
            self.ws_thread.start()
            
            self.logger.info("WebSocket connection thread started")
            return True
        
        except Exception as e:
            self.logger.error(f"Failed to connect WebSocket: {str(e)}")
            return False
    
    def _on_ws_open(self, ws: websocket.WebSocketApp, instruments: List[str]) -> None:
        """Handle WebSocket open."""
        try:
            auth_headers = self.auth.get_auth_headers()
            token = auth_headers["Authorization"].replace("Bearer ", "")
            
            # Subscribe to instruments
            subscribe_message = {
                "guid": "someguid",
                "method": "sub",
                "data": {
                    "mode": "ltpc",  # LTP + Close Price
                    "tokenized": True,
                    "tokens": instruments,
                }
            }
            
            ws.send(json.dumps(subscribe_message))
            self.logger.info(f"Subscribed to {len(instruments)} instruments")
        
        except Exception as e:
            self.logger.error(f"Error in WebSocket open: {str(e)}")
    
    def _on_ws_message(self, ws: websocket.WebSocketApp, message: str) -> None:
        """Handle WebSocket message."""
        try:
            data = json.loads(message)
            
            if "tk" in data and "ltp" in data:
                instrument = data.get("tk")
                price = data.get("ltp", 0)
                volume = data.get("v", 0)
                timestamp = datetime.now(self.ist)
                
                # Update market data
                self.market_data[instrument] = {
                    "price": price,
                    "volume": volume,
                    "timestamp": timestamp,
                }
                
                # Track VIX and spot separately
                if "India VIX" in str(instrument):
                    self.vix_price = price
                elif "Nifty 50" in str(instrument):
                    self.spot_price = price
                
                # Process tick
                self._process_tick(instrument, price, volume, timestamp)
                
                # Execute tick callbacks
                for callback in self.on_tick_callbacks:
                    try:
                        callback(instrument, price, volume, timestamp)
                    except Exception as e:
                        self.logger.error(f"Error in tick callback: {str(e)}")
        
        except json.JSONDecodeError:
            pass  # Ignore non-JSON messages
        except Exception as e:
            self.logger.error(f"Error processing WebSocket message: {str(e)}")
    
    def _on_ws_error(self, ws: websocket.WebSocketApp, error: Exception) -> None:
        """Handle WebSocket error."""
        self.logger.error(f"WebSocket error: {str(error)}")
    
    def _on_ws_close(self, ws: websocket.WebSocketApp, close_status_code, close_msg) -> None:
        """Handle WebSocket close."""
        self.logger.warning(f"WebSocket closed: {close_msg}")
        
        if not self._shutdown:
            self._reconnect()
    
    def _reconnect(self) -> None:
        """Attempt to reconnect to WebSocket."""
        if self._shutdown:
            return
        
        self.logger.info(f"Reconnecting in {self._reconnect_delay}s...")
        time.sleep(self._reconnect_delay)
        
        self._reconnect_delay = min(
            self._reconnect_delay * 2,
            self._max_reconnect_delay
        )
        
        instruments = list(self.market_data.keys())
        if instruments:
            self.connect_websocket(instruments)
    
    def _process_tick(self, instrument: str, price: float, volume: int, timestamp: datetime) -> None:
        """Process incoming tick and update candles."""
        try:
            # Add to tick history
            self.ticks[instrument].append({
                "timestamp": timestamp,
                "price": price,
                "volume": volume,
            })
            
            # Keep only last 1000 ticks per instrument
            if len(self.ticks[instrument]) > 1000:
                self.ticks[instrument] = self.ticks[instrument][-1000:]
            
            # Get or create current candle
            candle_interval = self.config.indicator.candle_interval * 60  # Convert to seconds
            rounded_time = timestamp - timedelta(seconds=timestamp.second % candle_interval,
                                                microsecond=timestamp.microsecond)
            
            if instrument not in self.current_candle:
                self.current_candle[instrument] = Candle(rounded_time, price)
            
            current = self.current_candle[instrument]
            
            # Check if we need to start a new candle
            if rounded_time > current.timestamp:
                # Save completed candle
                if instrument not in self.candles:
                    self.candles[instrument] = []
                
                self.candles[instrument].append(current)
                
                # Keep only last 100 candles
                if len(self.candles[instrument]) > 100:
                    self.candles[instrument] = self.candles[instrument][-100:]
                
                # Execute candle callbacks
                for callback in self.on_candle_callbacks:
                    try:
                        callback(instrument, current)
                    except Exception as e:
                        self.logger.error(f"Error in candle callback: {str(e)}")
                
                # Start new candle
                self.current_candle[instrument] = Candle(rounded_time, price)
                current = self.current_candle[instrument]
            
            # Update current candle
            current.update(price, volume)
        
        except Exception as e:
            self.logger.error(f"Error processing tick: {str(e)}")
    
    def get_candles_df(self, instrument: str) -> pd.DataFrame:
        """Get candles as pandas DataFrame."""
        if instrument not in self.candles or not self.candles[instrument]:
            return pd.DataFrame()
        
        candle_dicts = [c.to_dict() for c in self.candles[instrument]]
        df = pd.DataFrame(candle_dicts)
        
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.set_index('timestamp')
            df = df.sort_index()
        
        return df
    
    def fetch_historical_candles(self, instrument: str, interval: int = 300,
                                start_date: str = None, count: int = 100) -> pd.DataFrame:
        """Fetch historical candle data from Upstox API."""
        try:
            url = f"{self.auth.config.base_url}/historical-candle/{instrument}/{interval}"
            
            params = {"count": count}
            if start_date:
                params["from_date"] = start_date
            
            headers = self.auth.get_auth_headers()
            response = requests.get(url, headers=headers, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if "data" in data and "candles" in data["data"]:
                candles = data["data"]["candles"]
                df = pd.DataFrame(candles, columns=["timestamp", "open", "high", "low", "close", "volume"])
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df = df.set_index('timestamp')
                return df
            
            return pd.DataFrame()
        
        except Exception as e:
            self.logger.error(f"Failed to fetch historical candles: {str(e)}")
            return pd.DataFrame()
    
    def get_market_data(self, instrument: str) -> Optional[Dict[str, Any]]:
        """Get latest market data for an instrument."""
        return self.market_data.get(instrument)
    
    def get_ltp(self, instrument: str) -> Optional[float]:
        """Get last traded price for an instrument."""
        data = self.get_market_data(instrument)
        return data.get("price") if data else None
    
    def shutdown(self) -> None:
        """Shutdown data handler."""
        self._shutdown = True
        
        if self.ws:
            self.ws.close()
        
        if self.ws_thread:
            self.ws_thread.join(timeout=5)
        
        self.logger.info("Data handler shutdown complete")


# Global data handler instance
_data_handler: Optional[DataHandler] = None


def get_data_handler(config: Optional[Dict[str, Any]] = None) -> DataHandler:
    """Get or create global data handler instance."""
    global _data_handler
    if _data_handler is None:
        _data_handler = DataHandler(config)
    return _data_handler
