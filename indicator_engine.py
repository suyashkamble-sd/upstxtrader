"""Technical indicator calculation engine."""

from typing import Optional, Dict, Any, List
import pandas as pd
import numpy as np
from logger import get_logger
from config import get_config


class IndicatorEngine:
    """Calculates technical indicators efficiently."""
    
    def __init__(self):
        """Initialize indicator engine."""
        self.config = get_config()
        self.logger = get_logger()
        self.indicators: Dict[str, Dict[str, Any]] = {}
    
    def calculate_ema(self, data: pd.Series, period: int) -> pd.Series:
        """Calculate Exponential Moving Average."""
        return data.ewm(span=period, adjust=False).mean()
    
    def calculate_sma(self, data: pd.Series, period: int) -> pd.Series:
        """Calculate Simple Moving Average."""
        return data.rolling(window=period).mean()
    
    def calculate_atr(self, candles_df: pd.DataFrame, period: int = 14) -> Optional[float]:
        """Calculate Average True Range."""
        try:
            if candles_df.empty or len(candles_df) < period:
                return None
            
            df = candles_df.copy()
            
            # Calculate True Range
            df['h_l'] = df['high'] - df['low']
            df['h_c'] = abs(df['high'] - df['close'].shift())
            df['l_c'] = abs(df['low'] - df['close'].shift())
            
            df['tr'] = df[['h_l', 'h_c', 'l_c']].max(axis=1)
            df['atr'] = df['tr'].rolling(window=period).mean()
            
            return df['atr'].iloc[-1]
        
        except Exception as e:
            self.logger.error(f"Error calculating ATR: {str(e)}")
            return None
    
    def calculate_vwap(self, candles_df: pd.DataFrame) -> Optional[float]:
        """Calculate Volume Weighted Average Price."""
        try:
            if candles_df.empty:
                return None
            
            df = candles_df.copy()
            df['tp'] = (df['high'] + df['low'] + df['close']) / 3
            df['tp_v'] = df['tp'] * df['volume']
            df['cumsum_tp_v'] = df['tp_v'].cumsum()
            df['cumsum_v'] = df['volume'].cumsum()
            df['vwap'] = df['cumsum_tp_v'] / df['cumsum_v']
            
            return df['vwap'].iloc[-1]
        
        except Exception as e:
            self.logger.error(f"Error calculating VWAP: {str(e)}")
            return None
    
    def calculate_rsi(self, data: pd.Series, period: int = 14) -> Optional[float]:
        """Calculate Relative Strength Index."""
        try:
            if data.empty or len(data) < period:
                return None
            
            delta = data.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
            
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            
            return rsi.iloc[-1]
        
        except Exception as e:
            self.logger.error(f"Error calculating RSI: {str(e)}")
            return None
    
    def calculate_macd(self, data: pd.Series, fast: int = 12,
                      slow: int = 26, signal: int = 9) -> Optional[Dict[str, float]]:
        """Calculate MACD indicator."""
        try:
            if data.empty or len(data) < slow:
                return None
            
            ema_fast = self.calculate_ema(data, fast)
            ema_slow = self.calculate_ema(data, slow)
            
            macd_line = ema_fast - ema_slow
            signal_line = self.calculate_ema(macd_line, signal)
            histogram = macd_line - signal_line
            
            return {
                "macd": macd_line.iloc[-1],
                "signal": signal_line.iloc[-1],
                "histogram": histogram.iloc[-1],
            }
        
        except Exception as e:
            self.logger.error(f"Error calculating MACD: {str(e)}")
            return None
    
    def calculate_bollinger_bands(self, data: pd.Series, period: int = 20,
                                 std_dev: float = 2) -> Optional[Dict[str, float]]:
        """Calculate Bollinger Bands."""
        try:
            if data.empty or len(data) < period:
                return None
            
            sma = self.calculate_sma(data, period)
            std = data.rolling(window=period).std()
            
            upper_band = sma + (std * std_dev)
            lower_band = sma - (std * std_dev)
            
            return {
                "upper": upper_band.iloc[-1],
                "middle": sma.iloc[-1],
                "lower": lower_band.iloc[-1],
            }
        
        except Exception as e:
            self.logger.error(f"Error calculating Bollinger Bands: {str(e)}")
            return None
    
    def calculate_stochastic(self, candles_df: pd.DataFrame, period: int = 14,
                           smooth_k: int = 3, smooth_d: int = 3) -> Optional[Dict[str, float]]:
        """Calculate Stochastic Oscillator."""
        try:
            if candles_df.empty or len(candles_df) < period:
                return None
            
            df = candles_df.copy()
            
            df['l14'] = df['low'].rolling(window=period).min()
            df['h14'] = df['high'].rolling(window=period).max()
            
            df['k'] = ((df['close'] - df['l14']) / (df['h14'] - df['l14'])) * 100
            df['k_smooth'] = df['k'].rolling(window=smooth_k).mean()
            df['d'] = df['k_smooth'].rolling(window=smooth_d).mean()
            
            return {
                "k": df['k_smooth'].iloc[-1],
                "d": df['d'].iloc[-1],
            }
        
        except Exception as e:
            self.logger.error(f"Error calculating Stochastic: {str(e)}")
            return None
    
    def calculate_indicators(self, instrument: str, candles_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate all required indicators for the instrument."""
        try:
            if candles_df.empty:
                return {}
            
            close = candles_df['close']
            
            indicators = {
                "ema_5": self.calculate_ema(close, self.config.indicator.ema_short).iloc[-1],
                "ema_20": self.calculate_ema(close, self.config.indicator.ema_long).iloc[-1],
                "vwap": self.calculate_vwap(candles_df),
                "atr": self.calculate_atr(candles_df, self.config.indicator.atr_period),
                "atr_mean": self.calculate_atr(candles_df, self.config.indicator.atr_mean_period),
            }
            
            self.indicators[instrument] = indicators
            return indicators
        
        except Exception as e:
            self.logger.error(f"Error calculating indicators for {instrument}: {str(e)}")
            return {}
    
    def get_indicator(self, instrument: str, indicator_name: str) -> Optional[float]:
        """Get specific indicator value."""
        if instrument in self.indicators:
            return self.indicators[instrument].get(indicator_name)
        return None
    
    def get_all_indicators(self, instrument: str) -> Dict[str, Any]:
        """Get all indicators for an instrument."""
        return self.indicators.get(instrument, {})


# Global indicator engine instance
_indicator_engine: Optional[IndicatorEngine] = None


def get_indicator_engine() -> IndicatorEngine:
    """Get or create global indicator engine instance."""
    global _indicator_engine
    if _indicator_engine is None:
        _indicator_engine = IndicatorEngine()
    return _indicator_engine
