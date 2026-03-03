"""Backtesting engine for strategy validation."""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from logger import get_logger
from config import Config, TradingMode, get_config
from indicator_engine import IndicatorEngine
from strategy_engine import StrategyEngine
from risk_manager import RiskManager
from trailing_stop_manager import TrailingStopManager, Position
from performance_tracker import PerformanceTracker, Trade


class BacktestEngine:
    """Backtests trading strategies on historical data."""
    
    def __init__(self, config: Config = None):
        """Initialize backtester."""
        if config is None:
            config = Config(mode=TradingMode.BACKTEST)
        
        self.config = config
        self.logger = get_logger(config)
        
        # Strategy components
        self.indicator_engine = IndicatorEngine()
        self.strategy_engine = StrategyEngine()
        self.risk_manager = RiskManager()
        self.trailing_stop = TrailingStopManager()
        self.performance = PerformanceTracker()
        
        # Backtest data
        self.candles_data: Optional[pd.DataFrame] = None
        self.results: List[Dict[str, Any]] = []
        self.equity_curve: List[float] = []
    
    def load_historical_data(self, candles_df: pd.DataFrame) -> bool:
        """Load historical candle data."""
        try:
            if candles_df.empty:
                self.logger.error("Empty candle data provided")
                return False
            
            # Ensure required columns
            required_cols = ['open', 'high', 'low', 'close', 'volume']
            if not all(col in candles_df.columns for col in required_cols):
                self.logger.error("Missing required columns in candle data")
                return False
            
            self.candles_data = candles_df.copy()
            self.logger.info(f"Loaded {len(candles_df)} candles for backtesting")
            return True
        
        except Exception as e:
            self.logger.error(f"Error loading historical data: {str(e)}")
            return False
    
    def run_backtest(self) -> Dict[str, Any]:
        """Run backtest on loaded data."""
        try:
            if self.candles_data is None or self.candles_data.empty:
                return {"success": False, "error": "No data loaded"}
            
            self.logger.info("Starting backtest...")
            self.risk_manager.reset_daily_state()
            self.performance.reset_daily()
            
            candles = self.candles_data.copy()
            current_position: Optional[str] = None
            
            for idx, (timestamp, row) in enumerate(candles.iterrows()):
                # Skip first 15 candles for ORB formation
                if idx < 3:
                    if idx == 2:
                        # Set ORB after first 3 candles
                        self.strategy_engine.set_orb(
                            high=candles.iloc[:3]['high'].max(),
                            low=candles.iloc[:3]['low'].min()
                        )
                    continue
                
                current_price = row['close']
                
                # Check exit conditions
                should_exit = self.strategy_engine.should_exit()
                if should_exit["should_exit"] and current_position:
                    self._close_position(current_position, current_price, timestamp)
                    current_position = None
                
                # Update position if open
                if current_position:
                    pos_update = self.trailing_stop.update_position_price(
                        current_position, current_price
                    )
                    
                    if pos_update and pos_update.get("sl_hit"):
                        self._close_position(current_position, current_price, timestamp)
                        current_position = None
                
                # Check entry signals
                if not current_position:
                    # Calculate indicators
                    historical = candles.iloc[:idx+1]
                    indicators = self.indicator_engine.calculate_indicators(
                        "NIFTY", historical
                    )
                    
                    # Generate signal
                    entry_check = self.strategy_engine.check_entry_conditions(
                        spot_price=current_price,
                        option_price=current_price * 0.05,  # Synthetic option price
                        vix=20.0,  # Assume stable VIX
                        indicators=indicators
                    )
                    
                    if entry_check["signal"] in ["BUY_CALL", "BUY_PUT"]:
                        # Calculate position size
                        sl = self.strategy_engine.calculate_stop_loss(current_price, "CALL")
                        pos_size = self.risk_manager.calculate_position_size(
                            current_price, sl
                        )
                        
                        if pos_size["success"]:
                            # Open position
                            side = "CALL" if entry_check["signal"] == "BUY_CALL" else "PUT"
                            position_id = self.trailing_stop.open_position(
                                "NIFTY", current_price,
                                pos_size["contracts"],
                                side, timestamp
                            )
                            current_position = position_id
                            self.risk_manager.trades_today += 1
            
            # Close any remaining positions
            if current_position:
                last_price = candles.iloc[-1]['close']
                last_time = candles.index[-1]
                self._close_position(current_position, last_price, last_time)
            
            results = self._compile_results()
            self.logger.info("Backtest completed successfully")
            
            return {
                "success": True,
                "results": results,
            }
        
        except Exception as e:
            self.logger.error(f"Backtest error: {str(e)}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def _close_position(self, position_id: str, exit_price: float,
                       exit_time: datetime) -> None:
        """Close a position during backtest."""
        position = self.trailing_stop.positions.get(position_id)
        if not position:
            return
        
        # Calculate P&L
        if position.side == "CALL":
            pnl = (exit_price - position.entry_price) * position.contracts
        else:
            pnl = (position.entry_price - exit_price) * position.contracts
        
        # Deduct costs
        brokerage = self.config.backtest.brokerage_per_trade
        if self.config.backtest.stt_enabled:
            stt = max(pnl, 0) * self.config.risk.stt_rate
        else:
            stt = 0
        
        net_pnl = pnl - brokerage - stt
        
        # Record in performance tracker
        self.performance.add_trade(
            position.entry_time,
            position.entry_price,
            exit_time,
            exit_price,
            position.contracts,
            position.side,
            net_pnl
        )
        
        # Update risk manager
        if net_pnl < 0:
            self.risk_manager.record_trade_loss(abs(net_pnl))
        else:
            self.risk_manager.record_trade_win(net_pnl)
        
        # Close position
        self.trailing_stop.close_position(position_id)
    
    def _compile_results(self) -> Dict[str, Any]:
        """Compile backtest results."""
        metrics = self.performance.get_metrics()
        drawdown = self.performance.get_drawdown()
        equity = self.performance.get_equity_curve()
        
        # Calculate additional metrics
        if not equity.empty:
            returns = equity['cumulative_pnl'].pct_change().dropna()
            if len(returns) > 0 and returns.std() > 0:
                sharpe_ratio = (returns.mean() / returns.std()) * np.sqrt(252)
            else:
                sharpe_ratio = 0
            
            downside_returns = returns[returns < 0]
            if len(downside_returns) > 0 and downside_returns.std() > 0:
                sortino_ratio = (returns.mean() / downside_returns.std()) * np.sqrt(252)
            else:
                sortino_ratio = 0
        else:
            sharpe_ratio = 0
            sortino_ratio = 0
        
        # CAGR
        if self.config.backtest.initial_capital > 0:
            final_value = self.config.backtest.initial_capital + metrics["net_pnl"]
            cagr = ((final_value / self.config.backtest.initial_capital) ** (1/1)) - 1  # 1 year
        else:
            cagr = 0
        
        return {
            "summary": {
                "total_trades": metrics["total_trades"],
                "winning_trades": metrics["winning_trades"],
                "losing_trades": metrics["losing_trades"],
                "win_rate_percent": f"{metrics['win_rate']:.2f}",
                "net_pnl": f"₹{metrics['net_pnl']:.2f}",
                "profit_factor": f"{metrics['profit_factor']:.2f}",
                "expectancy": f"₹{metrics['expectancy']:.2f}",
            },
            "risk_metrics": {
                "max_drawdown": f"₹{drawdown['max_drawdown']:.2f}",
                "max_drawdown_percent": f"{drawdown['max_drawdown_percent']:.2f}%",
                "sharpe_ratio": f"{sharpe_ratio:.2f}",
                "sortino_ratio": f"{sortino_ratio:.2f}",
                "cagr": f"{cagr*100:.2f}%",
            },
            "details": metrics,
            "equity_curve": equity.to_dict() if not equity.empty else {},
        }
    
    def get_trade_log(self) -> pd.DataFrame:
        """Get detailed trade log."""
        if not self.performance.trades:
            return pd.DataFrame()
        
        return pd.DataFrame([trade.to_dict() for trade in self.performance.trades])
    
    def plot_results(self) -> Dict[str, Any]:
        """Prepare plotting data for results."""
        equity = self.performance.get_equity_curve()
        
        if equity.empty:
            return {}
        
        return {
            "equity_curve": {
                "timestamps": equity.index.tolist(),
                "values": equity['equity'].tolist(),
            },
            "cumulative_pnl": {
                "timestamps": equity.index.tolist(),
                "values": equity['cumulative_pnl'].tolist(),
            },
        }


# Global backtester instance
_backtester: Optional[BacktestEngine] = None


def get_backtester(config: Config = None) -> BacktestEngine:
    """Get or create global backtester instance."""
    global _backtester
    if _backtester is None:
        _backtester = BacktestEngine(config)
    return _backtester
