"""
Backtesting example for Upstox Trading System.
Demonstrates how to run backtests on historical data.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path

from config import Config, TradingMode
from logger import get_logger
from backtester import BacktestEngine


def generate_sample_data(days: int = 5, candles_per_day: int = 60) -> pd.DataFrame:
    """Generate synthetic NIFTY price data for backtesting."""
    
    # Starting price and time
    start_price = 18500.0
    start_date = datetime.now().replace(hour=9, minute=15, second=0, microsecond=0)
    
    candles = []
    current_price = start_price
    
    for day in range(days):
        day_start = start_date + timedelta(days=day)
        
        for candle in range(candles_per_day):
            # Random walk with slight uptrend
            daily_return = np.random.normal(0.0005, 0.002)
            open_price = current_price
            
            # Generate OHLC
            high = open_price * (1 + abs(np.random.normal(0.0005, 0.001)))
            low = open_price * max(0.98, 1 - abs(np.random.normal(0.0005, 0.001)))
            close = low + (high - low) * np.random.random()
            
            # Generate volume
            volume = np.random.randint(100000, 500000)
            
            timestamp = day_start + timedelta(minutes=candle*5)
            
            # Only add if within market hours (9:15 to 15:30)
            if timestamp.hour >= 9 and (timestamp.hour < 15 or (timestamp.hour == 15 and timestamp.minute < 30)):
                candles.append({
                    'timestamp': timestamp,
                    'open': open_price,
                    'high': high,
                    'low': low,
                    'close': close,
                    'volume': volume,
                })
                
                current_price = close * (1 + daily_return)
    
    df = pd.DataFrame(candles)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.set_index('timestamp')
    
    return df


def run_backtest_example():
    """Run example backtest."""
    
    print("\n" + "="*70)
    print("UPSTOX TRADING SYSTEM - BACKTESTING EXAMPLE")
    print("="*70)
    
    # Create config for backtesting
    config = Config(mode=TradingMode.BACKTEST)
    config.set_backtest_config(
        start_date="2024-01-01",
        end_date="2024-01-05"
    )
    
    logger = get_logger(config)
    logger.info("Starting backtest example...")
    
    # Generate sample data
    print("\n[1] Generating synthetic NIFTY data...")
    candles_df = generate_sample_data(days=5, candles_per_day=60)
    print(f"    Generated {len(candles_df)} candles")
    print(f"    Date range: {candles_df.index.min()} to {candles_df.index.max()}")
    print(f"    Price range: ₹{candles_df['low'].min():.2f} - ₹{candles_df['high'].max():.2f}")
    
    # Create backtester
    print("\n[2] Initializing backtester...")
    backtester = BacktestEngine(config)
    
    # Load historical data
    print("\n[3] Loading historical data...")
    if not backtester.load_historical_data(candles_df):
        print("ERROR: Failed to load data")
        return
    
    print(f"    Loaded {len(candles_df)} candles successfully")
    
    # Run backtest
    print("\n[4] Running backtest...")
    result = backtester.run_backtest()
    
    if not result["success"]:
        print(f"ERROR: {result.get('error')}")
        return
    
    # Display results
    print("\n" + "="*70)
    print("BACKTEST RESULTS")
    print("="*70)
    
    results = result["results"]
    summary = results.get("summary", {})
    risk_metrics = results.get("risk_metrics", {})
    details = results.get("details", {})
    
    # Summary section
    print("\n📊 SUMMARY")
    print("-" * 70)
    print(f"Total Trades:          {summary.get('total_trades', 0)}")
    print(f"Winning Trades:        {summary.get('winning_trades', 0)}")
    print(f"Losing Trades:         {summary.get('losing_trades', 0)}")
    print(f"Win Rate:              {summary.get('win_rate_percent', '--')}%")
    print(f"Net P&L:               {summary.get('net_pnl', '--')}")
    
    # Risk Metrics
    print("\n⚠️ RISK METRICS")
    print("-" * 70)
    print(f"Max Drawdown:          {risk_metrics.get('max_drawdown', '--')}")
    print(f"Max Drawdown %:        {risk_metrics.get('max_drawdown_percent', '--')}%")
    print(f"Sharpe Ratio:          {risk_metrics.get('sharpe_ratio', '--')}")
    print(f"Sortino Ratio:         {risk_metrics.get('sortino_ratio', '--')}")
    print(f"CAGR:                  {risk_metrics.get('cagr', '--')}%")
    
    # Detailed Metrics
    print("\n📈 DETAILED METRICS")
    print("-" * 70)
    print(f"Average Win:           ₹{details.get('avg_win', 0):.2f}")
    print(f"Average Loss:          ₹{details.get('avg_loss', 0):.2f}")
    print(f"Max Win:               ₹{details.get('max_win', 0):.2f}")
    print(f"Max Loss:              ₹{details.get('max_loss', 0):.2f}")
    print(f"Profit Factor:         {details.get('profit_factor', 0):.2f}")
    print(f"Expectancy:            {summary.get('expectancy', '--')}")
    
    # Trade Log
    print("\n📋 TRADE LOG")
    print("-" * 70)
    
    trade_log = backtester.get_trade_log()
    if not trade_log.empty:
        for idx, trade in trade_log.iterrows():
            entry_time = trade['entry_time']
            exit_time = trade['exit_time']
            pnl = trade['pnl']
            pnl_percent = trade['pnl_percent']
            side = trade['side']
            
            pnl_color = "✅" if pnl >= 0 else "❌"
            print(f"\nTrade #{idx + 1}:")
            print(f"  Side:          {side}")
            print(f"  Entry:         {entry_time} @ ₹{trade['entry_price']:.2f}")
            print(f"  Exit:          {exit_time} @ ₹{trade['exit_price']:.2f}")
            print(f"  Quantity:      {trade['quantity']}")
            print(f"  P&L:           {pnl_color} ₹{pnl:.2f} ({pnl_percent:.2f}%)")
    else:
        print("No trades executed during backtest period")
    
    # Save report
    print("\n[5] Saving report...")
    backtester.performance.save_report_csv("backtest_report.csv")
    print("    Report saved to backtest_report.csv")
    
    print("\n" + "="*70)
    print("BACKTEST COMPLETED SUCCESS FULLY")
    print("="*70 + "\n")


def run_comparison_backtest():
    """Run backtest with different parameters for comparison."""
    
    print("\n" + "="*70)
    print("RUNNING PARAMETER COMPARISON BACKTEST")
    print("="*70)
    
    # Generate data once
    print("\nGenerating sample data...")
    candles_df = generate_sample_data(days=20, candles_per_day=60)
    
    # Test different capital amounts
    capital_amounts = [50000, 100000, 200000]
    results_comparison = {}
    
    for capital in capital_amounts:
        print(f"\nBacktesting with capital: ₹{capital}")
        
        config = Config(mode=TradingMode.BACKTEST)
        config.risk.capital = capital
        config.set_backtest_config(
            start_date="2024-01-01",
            end_date="2024-01-20"
        )
        
        backtester = BacktestEngine(config)
        backtester.load_historical_data(candles_df)
        result = backtester.run_backtest()
        
        if result["success"]:
            metrics = result["results"]["summary"]
            results_comparison[capital] = metrics
            print(f"  Total Trades: {metrics['total_trades']}")
            print(f"  Net P&L: {metrics['net_pnl']}")
            print(f"  Win Rate: {metrics['win_rate_percent']}%")
    
    # Compare results
    print("\n" + "-"*70)
    print("COMPARISON SUMMARY")
    print("-"*70)
    print(f"{'Capital':<15} {'Trades':<10} {'P&L':<15} {'Win Rate':<15}")
    print("-"*70)
    
    for capital, metrics in results_comparison.items():
        print(f"₹{capital:<13} {metrics['total_trades']:<10} "
              f"{metrics['net_pnl']:<15} {metrics['win_rate_percent']}%")


def main():
    """Main entry point."""
    
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "comparison":
        run_comparison_backtest()
    else:
        run_backtest_example()


if __name__ == "__main__":
    main()
