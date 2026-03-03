"""Main trading system with event-driven architecture."""

import signal
import time
from typing import Optional
from datetime import datetime, time as dt_time
from pytz import timezone
from pathlib import Path

from config import get_config, TradingMode
from logger import get_logger
from auth import get_auth
from data_handler import get_data_handler
from indicator_engine import get_indicator_engine
from strategy_engine import get_strategy_engine
from risk_manager import get_risk_manager
from trailing_stop_manager import get_trailing_stop_manager
from order_manager import get_order_manager
from performance_tracker import get_performance_tracker
from state_manager import get_state_manager


class TradingSystem:
    """Main trading system orchestrator."""
    
    def __init__(self, mode: TradingMode = TradingMode.LIVE):
        """Initialize trading system."""
        self.config = get_config(mode)
        self.logger = get_logger(self.config)
        self.auth = get_auth()
        self.data_handler = get_data_handler()
        self.indicator_engine = get_indicator_engine()
        self.strategy_engine = get_strategy_engine()
        self.risk_manager = get_risk_manager()
        self.trailing_stop = get_trailing_stop_manager()
        self.order_manager = get_order_manager()
        self.performance = get_performance_tracker()
        self.state_manager = get_state_manager()
        
        self.ist = timezone('Asia/Kolkata')
        self._running = False
        self._current_position: Optional[str] = None
        
        self.logger.info(f"Trading system initialized in {mode.value} mode")
    
    def start(self) -> None:
        """Start the trading system."""
        try:
            self._running = True
            
            self.logger.info("Starting trading system...")
            
            # Setup signal handlers for graceful shutdown
            signal.signal(signal.SIGINT, self._signal_handler)
            signal.signal(signal.SIGTERM, self._signal_handler)
            
            # Reset daily state
            self.risk_manager.reset_daily_state()
            self.performance.reset_daily()
            
            # Connect to market data
            instruments = [
                self.config.market.nifty_spot_instrument,
                self.config.market.nifty_vix_instrument,
            ]
            
            if not self.data_handler.connect_websocket(instruments):
                self.logger.error("Failed to connect to market data")
                return
            
            # Register callbacks
            self.data_handler.register_candle_callback(self._on_candle_complete)
            
            # Run main loop
            self._run_main_loop()
        
        except Exception as e:
            self.logger.critical(f"Fatal error in trading system: {str(e)}")
        finally:
            self.shutdown()
    
    def _on_candle_complete(self, instrument: str, candle) -> None:
        """Handle candle completion event."""
        try:
            current_time = datetime.now(self.ist).time()
            
            # Check market hours
            if not self._is_market_open(current_time):
                return
            
            # Get latest market data
            candles_df = self.data_handler.get_candles_df(instrument)
            spot_price = self.data_handler.spot_price
            vix_price = self.data_handler.vix_price
            
            if candles_df.empty or spot_price == 0:
                return
            
            # Form ORB on 15th minute
            if not self.strategy_engine.orb_formed:
                if len(candles_df) >= 3:
                    self.strategy_engine.set_orb(
                        high=candles_df['high'].iloc[:3].max(),
                        low=candles_df['low'].iloc[:3].min()
                    )
            
            # Calculate indicators
            indicators = self.indicator_engine.calculate_indicators(
                instrument, candles_df
            )
            
            if not indicators:
                return
            
            # Check exit conditions
            exit_check = self.strategy_engine.should_exit()
            if exit_check["should_exit"] and self._current_position:
                self._close_position(spot_price)
            
            # Update open position
            if self._current_position:
                self.trailing_stop.update_position_price(
                    self._current_position, spot_price
                )
                
                position = self.trailing_stop.get_position(self._current_position)
                if position and self._check_stop_loss_hit(position):
                    self._close_position(spot_price)
            
            # Check entry signals
            if not self._current_position:
                entry_check = self.strategy_engine.check_entry_conditions(
                    spot_price=spot_price,
                    option_price=self._get_synthetic_option_price(spot_price),
                    vix=vix_price,
                    indicators=indicators
                )
                
                if entry_check["signal"] in ["BUY_CALL", "BUY_PUT"]:
                    self._open_position(entry_check["signal"], spot_price, indicators)
            
            # Log state
            self.logger.debug(f"Candle {instrument}: Close={spot_price}, "
                            f"EMA5={indicators.get('ema_5'):.2f}, "
                            f"EMA20={indicators.get('ema_20'):.2f}, "
                            f"VIX={vix_price:.2f}")
        
        except Exception as e:
            self.logger.error(f"Error processing candle: {str(e)}")
    
    def _open_position(self, signal: str, entry_price: float, indicators: dict) -> None:
        """Open a new trading position."""
        try:
            # Calculate position size
            sl_price = self.strategy_engine.calculate_stop_loss(entry_price, signal)
            pos_size_result = self.risk_manager.calculate_position_size(
                entry_price, sl_price
            )
            
            if not pos_size_result["success"]:
                self.logger.warning(f"Position sizing failed: {pos_size_result['reason']}")
                return
            
            contracts = pos_size_result["contracts"]
            side = "CALL" if signal == "BUY_CALL" else "PUT"
            
            # Place entry order
            order_result = self.order_manager.place_order(
                instrument=f"NIFTY_{side}",
                quantity=contracts,
                price=entry_price,
                side="BUY"
            )
            
            if not order_result["success"]:
                self.logger.error(f"Failed to place order: {order_result.get('error')}")
                return
            
            # Create position
            position_id = self.trailing_stop.open_position(
                "NIFTY", entry_price, contracts, side, datetime.now(self.ist)
            )
            
            # Place stop loss order
            self.order_manager.place_order(
                instrument=f"NIFTY_{side}",
                quantity=contracts,
                price=sl_price,
                side="SELL"
            )
            
            self._current_position = position_id
            self.risk_manager.trades_today += 1
            
            self.logger.log_signal({
                "signal": signal,
                "entry_price": entry_price,
                "stop_loss": sl_price,
                "contracts": contracts,
                "ema5": indicators.get("ema_5"),
                "ema20": indicators.get("ema_20"),
            })
        
        except Exception as e:
            self.logger.error(f"Error opening position: {str(e)}")
    
    def _close_position(self, exit_price: float) -> None:
        """Close open trading position."""
        try:
            if not self._current_position:
                return
            
            position_info = self.trailing_stop.get_position(self._current_position)
            if not position_info:
                return
            
            # Calculate P&L
            if position_info["side"] == "CALL":
                pnl = (exit_price - position_info["entry_price"]) * position_info["contracts"]
            else:
                pnl = (position_info["entry_price"] - exit_price) * position_info["contracts"]
            
            # Close position
            self.trailing_stop.close_position(self._current_position)
            
            # Place exit order
            self.order_manager.place_order(
                instrument=f"NIFTY_{position_info['side']}",
                quantity=position_info["contracts"],
                price=exit_price,
                side="SELL"
            )
            
            # Record performance
            self.performance.add_trade(
                entry_time=position_info["entry_time"],
                entry_price=position_info["entry_price"],
                exit_time=datetime.now(self.ist),
                exit_price=exit_price,
                quantity=position_info["contracts"],
                side=position_info["side"],
                pnl=pnl
            )
            
            # Update risk metrics
            if pnl < 0:
                self.risk_manager.record_trade_loss(abs(pnl))
                self.risk_manager.check_consecutive_losses(True)
            else:
                self.risk_manager.record_trade_win(pnl)
                self.risk_manager.check_consecutive_losses(False)
            
            self.logger.log_trade({
                "event": "position_closed",
                "entry": position_info["entry_price"],
                "exit": exit_price,
                "pnl": pnl,
                "side": position_info["side"],
            })
            
            self._current_position = None
        
        except Exception as e:
            self.logger.error(f"Error closing position: {str(e)}")
    
    def _check_stop_loss_hit(self, position: dict) -> bool:
        """Check if stop loss is triggered."""
        current_price = position["current_price"]
        sl = position["stop_loss"]
        side = position["side"]
        
        if side == "CALL":
            return current_price <= sl
        else:
            return current_price >= sl
    
    def _is_market_open(self, current_time: dt_time) -> bool:
        """Check if market is open."""
        market_open = self.config.strategy.market_open_time
        market_close = self.config.strategy.market_close_time
        
        return market_open <= current_time < market_close
    
    def _get_synthetic_option_price(self, spot_price: float) -> float:
        """Generate synthetic option price for backtest."""
        return spot_price * 0.05
    
    def _run_main_loop(self) -> None:
        """Run main trading loop."""
        last_report_time = None
        
        while self._running:
            try:
                current_time = datetime.now(self.ist)
                current_date_time = current_time.time()
                
                # Generate daily report at 3:20 PM
                if (current_date_time.hour == 15 and current_date_time.minute >= 20):
                    if last_report_time != current_time.date():
                        self._generate_daily_report()
                        last_report_time = current_time.date()
                
                # Check if market has closed
                if current_date_time >= self.config.strategy.market_close_time:
                    if self._current_position:
                        self._close_position(self.data_handler.spot_price)
                    
                    self.logger.info("Market closed, stopping trading")
                    break
                
                time.sleep(1)
            
            except Exception as e:
                self.logger.error(f"Error in main loop: {str(e)}")
                time.sleep(5)
    
    def _generate_daily_report(self) -> None:
        """Generate daily performance report."""
        try:
            report = self.performance.generate_report()
            
            self.logger.info("="*60)
            self.logger.info("DAILY PERFORMANCE REPORT")
            self.logger.info("="*60)
            self.logger.info(str(report))
            self.logger.info("="*60)
            
            # Save to CSV
            self.performance.save_report_csv("daily_report.csv")
            
            # Print summary
            self.performance.print_summary()
        
        except Exception as e:
            self.logger.error(f"Error generating report: {str(e)}")
    
    def _signal_handler(self, sig, frame) -> None:
        """Handle shutdown signals."""
        self.logger.info(f"Received signal {sig}, initiating shutdown...")
        self._running = False
    
    def shutdown(self) -> None:
        """Shutdown trading system."""
        try:
            self.logger.info("Shutting down trading system...")
            
            # Close any open position
            if self._current_position:
                self._close_position(self.data_handler.spot_price)
            
            # Disconnect data handler
            self.data_handler.shutdown()
            
            # Shutdown auth
            self.auth.shutdown()
            
            # Generate final report
            self._generate_daily_report()
            
            self.logger.info("Trading system shutdown complete")
        
        except Exception as e:
            self.logger.error(f"Error during shutdown: {str(e)}")


def main():
    """Main entry point."""
    system = TradingSystem(mode=TradingMode.LIVE)
    system.start()


if __name__ == "__main__":
    main()
