"""Configuration module for Upstox algorithmic trading system."""

import os
from dataclasses import dataclass
from datetime import time
from typing import List
from enum import Enum


class TradingMode(Enum):
    """Trading mode enumeration."""
    LIVE = "live"
    BACKTEST = "backtest"
    PAPER = "paper"


@dataclass
class AuthConfig:
    """OAuth2 authentication configuration."""
    api_key: str
    api_secret: str
    redirect_uri: str
    access_token: str
    token_refresh_url: str = "https://api.upstox.com/v2/login/authorization/token"
    base_url: str = "https://api.upstox.com/v2"
    
    @classmethod
    def from_env(cls) -> "AuthConfig":
        """Load authentication config from environment variables."""
        return cls(
            api_key=os.getenv("UPSTOX_API_KEY", ""),
            api_secret=os.getenv("UPSTOX_API_SECRET", ""),
            redirect_uri=os.getenv("UPSTOX_REDIRECT_URI", ""),
            access_token=os.getenv("UPSTOX_ACCESS_TOKEN", ""),
        )


@dataclass
class MarketConfig:
    """Market data configuration."""
    tick_size: float = 0.05
    lot_size: int = 50
    nifty_spot_instrument: str = "NSE_INDEX|Nifty 50"
    nifty_vix_instrument: str = "NSE_INDEX|India VIX"
    banknifty_spot_instrument: str = "NSE_INDEX|Nifty Bank"
    websocket_url: str = "wss://api.upstox.com/v2/feed/websocket"


@dataclass
class IndicatorConfig:
    """Technical indicator configuration."""
    ema_short: int = 5
    ema_long: int = 20
    atr_period: int = 14
    atr_mean_period: int = 20
    candle_interval: int = 5  # 5-minute candles
    historical_candles: int = 100  # Number of candles for initial setup


@dataclass
class VolatilityFilterConfig:
    """Volatility filter configuration."""
    atr_min_threshold: bool = True  # Require ATR > ATR mean
    vix_max: float = 22.0  # Max VIX for trading
    vix_min: float = 11.0  # Min VIX for trading


@dataclass
class MacroFilterConfig:
    """Macro event filter configuration."""
    enabled: bool = True
    rbi_policy_dates: List[str] = None  # Format: "YYYY-MM-DD"
    
    def __post_init__(self):
        if self.rbi_policy_dates is None:
            self.rbi_policy_dates = [
                "2026-02-12",  # RBI Policy (example)
            ]


@dataclass
class StrategyConfig:
    """Strategy configuration."""
    instrument: str = "NIFTY"  # NIFTY or BANKNIFTY
    orb_minutes: int = 15  # Opening Range Breakout period
    no_entry_after: time = time(14, 45)  # 2:45 PM
    force_exit_time: time = time(15, 10)  # 3:10 PM
    market_close_time: time = time(15, 30)  # 3:30 PM (NSE close)
    market_open_time: time = time(9, 15)  # 9:15 AM


@dataclass
class RiskConfig:
    """Risk management configuration."""
    capital: float = 50000.0  # ₹50,000
    risk_per_trade: float = 0.05  # 5% per trade
    max_daily_loss: float = 5000.0  # ₹5,000
    max_trades_per_day: int = 2
    consecutive_loss_limit: int = 3
    brokerage_per_trade: float = 50.0  # ₹50 per trade
    stt_rate: float = 0.001  # 0.1% STT on options
    exchange_charges: float = 10.0  # ₹10 per trade


@dataclass
class TrailingStopConfig:
    """Trailing stop loss configuration."""
    initial_sl_percent: float = 0.30  # 30% SL from entry
    breakeven_at_percent: float = 0.40  # Move to breakeven at 40% profit
    trail_percent: float = 0.10  # Trail 10% from highest price


@dataclass
class BacktestConfig:
    """Backtesting configuration."""
    start_date: str  # Format: "YYYY-MM-DD"
    end_date: str  # Format: "YYYY-MM-DD"
    initial_capital: float = 50000.0
    brokerage_per_trade: float = 50.0
    stt_enabled: bool = True
    slippage_percent: float = 0.01  # 1% slippage


@dataclass
class LogConfig:
    """Logging configuration."""
    log_file: str = "trading_system.log"
    log_level: str = "INFO"
    console_output: bool = True
    file_output: bool = True
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    backup_count: int = 5


@dataclass
class DashboardConfig:
    """Dashboard configuration."""
    host: str = "0.0.0.0"
    port: int = 8000
    refresh_interval: int = 2000  # milliseconds
    enable_cors: bool = True


class Config:
    """Main configuration class."""
    
    def __init__(self, mode: TradingMode = TradingMode.LIVE):
        self.mode = mode
        self.auth = AuthConfig.from_env()
        self.market = MarketConfig()
        self.indicator = IndicatorConfig()
        self.volatility_filter = VolatilityFilterConfig()
        self.macro_filter = MacroFilterConfig()
        self.strategy = StrategyConfig()
        self.risk = RiskConfig()
        self.trailing_stop = TrailingStopConfig()
        self.log = LogConfig()
        self.dashboard = DashboardConfig()
        self.backtest: BacktestConfig = None
    
    def set_backtest_config(self, start_date: str, end_date: str) -> None:
        """Set backtesting configuration."""
        self.backtest = BacktestConfig(
            start_date=start_date,
            end_date=end_date,
        )
    
    def validate(self) -> bool:
        """Validate configuration."""
        if self.mode == TradingMode.LIVE:
            if not self.auth.api_key or not self.auth.api_secret:
                raise ValueError("API credentials required for live trading")
        return True


# Global config instance
_config: Config = None


def get_config(mode: TradingMode = TradingMode.LIVE) -> Config:
    """Get or create global configuration instance."""
    global _config
    if _config is None:
        _config = Config(mode=mode)
        _config.validate()
    return _config
