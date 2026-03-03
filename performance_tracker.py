"""Performance tracking and reporting."""

from typing import Dict, List, Any, Optional
from datetime import datetime
from pathlib import Path
import pandas as pd
import numpy as np
from logger import get_logger
from config import get_config


class Trade:
    """Represents a completed trade."""
    
    def __init__(self, entry_time: datetime, entry_price: float,
                exit_time: datetime, exit_price: float,
                quantity: int, side: str, pnl: float):
        self.entry_time = entry_time
        self.entry_price = entry_price
        self.exit_time = exit_time
        self.exit_price = exit_price
        self.quantity = quantity
        self.side = side
        self.pnl = pnl
        self.pnl_percent = (pnl / (entry_price * quantity)) * 100 if entry_price > 0 else 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert trade to dictionary."""
        return {
            "entry_time": self.entry_time.isoformat(),
            "entry_price": self.entry_price,
            "exit_time": self.exit_time.isoformat(),
            "exit_price": self.exit_price,
            "quantity": self.quantity,
            "side": self.side,
            "pnl": self.pnl,
            "pnl_percent": self.pnl_percent,
        }


class PerformanceTracker:
    """Tracks trading performance metrics."""
    
    def __init__(self):
        """Initialize performance tracker."""
        self.config = get_config()
        self.logger = get_logger()
        
        self.trades: List[Trade] = []
        self.daily_pnl: float = 0.0
        self.daily_trades: int = 0
        self.winning_trades: int = 0
        self.losing_trades: int = 0
    
    def add_trade(self, entry_time: datetime, entry_price: float,
                 exit_time: datetime, exit_price: float,
                 quantity: int, side: str, pnl: float) -> None:
        """Record a completed trade."""
        try:
            trade = Trade(entry_time, entry_price, exit_time, exit_price,
                         quantity, side, pnl)
            
            self.trades.append(trade)
            self.daily_pnl += pnl
            self.daily_trades += 1
            
            if pnl > 0:
                self.winning_trades += 1
            elif pnl < 0:
                self.losing_trades += 1
            
            self.logger.log_trade({
                "event": "trade_completed",
                "pnl": pnl,
                "pnl_percent": trade.pnl_percent,
                "side": side,
                "daily_pnl": self.daily_pnl,
            })
        
        except Exception as e:
            self.logger.error(f"Error adding trade: {str(e)}")
    
    def get_metrics(self) -> Dict[str, Any]:
        """Calculate and return all performance metrics."""
        if not self.trades:
            return {
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "net_pnl": 0.0,
                "avg_win": 0.0,
                "avg_loss": 0.0,
                "max_win": 0.0,
                "max_loss": 0.0,
                "profit_factor": 0.0,
                "expectancy": 0.0,
            }
        
        # P&L statistics
        pnls = [trade.pnl for trade in self.trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]
        
        net_pnl = sum(pnls)
        win_count = len(wins)
        loss_count = len(losses)
        total_trades = len(self.trades)
        
        win_rate = (win_count / total_trades * 100) if total_trades > 0 else 0
        
        avg_win = sum(wins) / len(wins) if wins else 0
        avg_loss = abs(sum(losses)) / len(losses) if losses else 0
        
        max_win = max(wins) if wins else 0
        max_loss = min(losses) if losses else 0
        
        # Profit factor
        total_wins = sum(wins) if wins else 0
        total_losses = abs(sum(losses)) if losses else 0
        profit_factor = total_wins / total_losses if total_losses > 0 else 0
        
        # Expectancy
        expectancy = (win_rate / 100 * avg_win) - ((100 - win_rate) / 100 * avg_loss)
        
        return {
            "total_trades": total_trades,
            "winning_trades": win_count,
            "losing_trades": loss_count,
            "win_rate": win_rate,
            "net_pnl": net_pnl,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "max_win": max_win,
            "max_loss": max_loss,
            "profit_factor": profit_factor,
            "expectancy": expectancy,
        }
    
    def get_drawdown(self) -> Dict[str, Any]:
        """Calculate maximum drawdown."""
        if not self.trades:
            return {
                "max_drawdown": 0.0,
                "max_drawdown_percent": 0.0,
                "current_drawdown": 0.0,
            }
        
        pnls = [trade.pnl for trade in self.trades]
        cumsum = pd.Series(pnls).cumsum()
        
        running_max = cumsum.expanding().max()
        drawdown = cumsum - running_max
        
        max_drawdown = drawdown.min()
        max_drawdown_percent = (max_drawdown / self.config.risk.capital) * 100
        
        return {
            "max_drawdown": max_drawdown,
            "max_drawdown_percent": max_drawdown_percent,
            "current_drawdown": drawdown.iloc[-1] if len(drawdown) > 0 else 0.0,
        }
    
    def get_equity_curve(self) -> pd.DataFrame:
        """Get equity curve as DataFrame."""
        if not self.trades:
            return pd.DataFrame()
        
        data = []
        cumsum_pnl = 0.0
        
        for trade in self.trades:
            cumsum_pnl += trade.pnl
            data.append({
                "timestamp": trade.exit_time,
                "equity": self.config.risk.capital + cumsum_pnl,
                "cumulative_pnl": cumsum_pnl,
                "trade_number": len(data) + 1,
            })
        
        df = pd.DataFrame(data)
        df = df.set_index('timestamp')
        return df
    
    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive performance report."""
        metrics = self.get_metrics()
        drawdown = self.get_drawdown()
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_trades": metrics["total_trades"],
                "win_rate": f"{metrics['win_rate']:.2f}%",
                "net_pnl": f"₹{metrics['net_pnl']:.2f}",
                "profit_factor": f"{metrics['profit_factor']:.2f}",
                "expectancy": f"₹{metrics['expectancy']:.2f}",
            },
            "details": metrics,
            "drawdown": drawdown,
        }
        
        return report
    
    def save_report_csv(self, filename: str = "trading_report.csv") -> None:
        """Save trades to CSV file."""
        try:
            if not self.trades:
                self.logger.warning("No trades to save")
                return
            
            df = pd.DataFrame([trade.to_dict() for trade in self.trades])
            
            output_path = Path(filename)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            df.to_csv(output_path, index=False)
            self.logger.info(f"Report saved to {filename}")
        
        except Exception as e:
            self.logger.error(f"Error saving report: {str(e)}")
    
    def print_summary(self) -> None:
        """Print text summary of performance."""
        report = self.generate_report()
        
        print("\n" + "="*60)
        print("TRADING PERFORMANCE SUMMARY")
        print("="*60)
        print(f"Date: {report['timestamp']}")
        print("-"*60)
        
        summary = report['summary']
        for key, value in summary.items():
            print(f"{key.upper():<20}: {value}")
        
        print("-"*60)
        dd = report['drawdown']
        print(f"{'Max Drawdown':<20}: ₹{dd['max_drawdown']:.2f} ({dd['max_drawdown_percent']:.2f}%)")
        print("="*60 + "\n")
    
    def reset_daily(self) -> None:
        """Reset daily tracking."""
        self.trades = []
        self.daily_pnl = 0.0
        self.daily_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.logger.info("Daily performance tracker reset")


# Global performance tracker instance
_performance_tracker: Optional[PerformanceTracker] = None


def get_performance_tracker() -> PerformanceTracker:
    """Get or create global performance tracker instance."""
    global _performance_tracker
    if _performance_tracker is None:
        _performance_tracker = PerformanceTracker()
    return _performance_tracker
