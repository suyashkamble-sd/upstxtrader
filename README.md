# Upstox Algorithmic Trading System

A production-grade, event-driven algorithmic trading system for NSE derivatives built with Python and Upstox API.

**Capital:** ₹50,000 | **Instruments:** NIFTY/BANKNIFTY Weekly Options | **Deployment:** Linux VPS

---

## 🎯 Features

### Core Trading
- **Event-driven architecture** with WebSocket market data
- **Opening Range Breakout (ORB)** strategy for 5-minute candles
- **Multi-filter system**: Volatility, Macro Events, Risk Management
- **Dynamic trailing stops** with breakeven management
- **Intraday-only trading** with force exit at 3:10 PM

### Risk Management
- **Per-trade risk sizing**: 5% of capital
- **Daily loss limit**: ₹5,000
- **Max trades per day**: 2 trades
- **Kill switch**: After 3 consecutive losses
- **Position monitoring**: Real-time P&L tracking

### Market Data
- **WebSocket connectivity** for real-time ticks
- **Auto-reconnection** with exponential backoff
- **5-minute OHLC candle building** from tick data
- **Technical indicators**: EMA, VWAP, ATR
- **Volatility filters**: VIX and ATR-based

### Backtesting
- **Accurate simulation** with brokerage, STT, slippage
- **Performance metrics**: Sharpe, Sortino, Max Drawdown
- **Trade log export** to CSV
- **Equity curve tracking** and analysis

### Dashboard
- **Real-time monitoring** with auto-refresh
- **Interactive charts** (Chart.js)
- **Live market data** display
- **Position tracking** and P&L monitoring
- **Performance summary** and risk status

---

## 📁 Project Structure

```
project/
├── config.py                    # Configuration management
├── auth.py                      # OAuth2 authentication
├── logger.py                    # Structured logging
├── data_handler.py              # WebSocket & market data
├── indicator_engine.py          # Technical indicators
├── volatility_filter.py         # Volatility-based filters
├── macro_filter.py              # RBI policy & macro events
├── strategy_engine.py           # ORB strategy logic
├── risk_manager.py              # Position sizing & risk checks
├── trailing_stop_manager.py     # Dynamic stop loss
├── order_manager.py             # Order placement & tracking
├── performance_tracker.py       # P&L and metrics
├── state_manager.py             # State persistence
├── backtester.py                # Backtesting engine
├── main.py                      # Main trading loop
├── backtest_example.py          # Example backtest scripts
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variables template
│
├── web/
│   ├── app.py                   # FastAPI application
│   ├── templates/
│   │   └── dashboard.html       # Dashboard HTML
│   └── static/
│       ├── dashboard.js         # Dashboard JavaScript
│       └── styles.css           # Dashboard styles
│
└── README.md                    # This file
```

---

## 🚀 Quick Start

### 1. Prerequisites
- Python 3.11+
- Linux/Windows/macOS
- Upstox API credentials
- ₹50,000 trading capital

### 2. Installation

```bash
# Clone or create project directory
mkdir upstxtrader
cd upstxtrader

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your credentials
# UPSTOX_API_KEY=your_key
# UPSTOX_API_SECRET=your_secret
# UPSTOX_REDIRECT_URI=http://localhost:8001/callback
# UPSTOX_ACCESS_TOKEN=your_token
```

### 4. OAuth2 Authentication

The system requires OAuth2 access token from Upstox:

```python
from auth import get_auth

auth = get_auth()
print(auth.get_authorization_url())  # Opens browser for login
# After login, copy auth code and exchange it
auth.exchange_code_for_token(auth_code)
```

### 5. Run Trading System

```bash
# Live trading
python main.py

# Paper trading (simulation mode)
# Modify config.py: change TradingMode to PAPER
python main.py
```

### 6. Access Dashboard

Open browser: `http://localhost:8000`

---

## 📊 Backtesting

### Quick Backtest

```bash
python backtest_example.py
```

### Custom Backtest

```python
from config import Config, TradingMode
from backtester import BacktestEngine
import pandas as pd

# Create config
config = Config(mode=TradingMode.BACKTEST)
config.set_backtest_config("2024-01-01", "2024-01-31")

# Run backtest
backtester = BacktestEngine(config)
backtester.load_historical_data(candles_df)
results = backtester.run_backtest()

# View results
print(results["results"]["summary"])
```

### Comparison Backtest

```bash
python backtest_example.py comparison
```

---

## 🔧 Configuration Guide

### Strategy Parameters (`config.py`)

```python
# ORB period
strategy.orb_minutes = 15  # First 15 minutes

# Entry cutoff
strategy.no_entry_after = time(14, 45)  # 2:45 PM

# Force exit
strategy.force_exit_time = time(15, 10)  # 3:10 PM
```

### Risk Management

```python
# Capital and risk
risk.capital = 50000.0
risk.risk_per_trade = 0.05  # 5%
risk.max_daily_loss = 5000.0
risk.max_trades_per_day = 2
```

### Volatility Filters

```python
# VIX limits
volatility_filter.vix_max = 22.0
volatility_filter.vix_min = 11.0

# ATR minimum
volatility_filter.atr_min_threshold = True
```

### Trailing Stop

```python
# Initial SL
trailing_stop.initial_sl_percent = 0.30  # 30% from entry

# Breakeven at
trailing_stop.breakeven_at_percent = 0.40  # 40% profit

# Trail amount
trailing_stop.trail_percent = 0.20  # 20% from high
```

---

## 📈 Dashboard Features

### Live Section
- Spot price (NIFTY/BANKNIFTY)
- India VIX level
- ORB High/Low
- ATR & indicators
- Current signal

### Position Section
- Entry price & time
- Current price
- Stop loss level
- Trailing SL status
- Unrealized P&L
- Position size

### Risk Status
- Daily loss used
- Kill switch state
- Filter status
- Trade count
- Capital remaining

### Performance
- Total trades
- Win rate
- Net P&L
- Max drawdown
- Equity curve
- Trade log table

---

## 🐧 Linux VPS Deployment

### 1. Server Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python 3.11
sudo apt install python3.11 python3.11-venv -y

# Install supervisor for process management
sudo apt install supervisor -y
```

### 2. Deploy Application

```bash
# Create application directory
cd /opt
sudo mkdir upstxtrader
cd upstxtrader

# Upload project files (via git or SCP)
git clone <your-repo> .

# Create venv
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Supervisor

Create `/etc/supervisor/conf.d/upstxtrader.conf`:

```ini
[program:upstxtrader-trading]
directory=/opt/upstxtrader
command=/opt/upstxtrader/venv/bin/python main.py
autostart=true
autorestart=true
user=ubuntu
environment=PATH="/opt/upstxtrader/venv/bin"
stderr_logfile=/var/log/upstxtrader/trading.err.log
stdout_logfile=/var/log/upstxtrader/trading.out.log

[program:upstxtrader-dashboard]
directory=/opt/upstxtrader
command=/opt/upstxtrader/venv/bin/python -m web.app
autostart=true
autorestart=true
user=ubuntu
environment=PATH="/opt/upstxtrader/venv/bin"
stderr_logfile=/var/log/upstxtrader/dashboard.err.log
stdout_logfile=/var/log/upstxtrader/dashboard.out.log
```

### 4. Create Log Directory

```bash
sudo mkdir -p /var/log/upstxtrader
sudo chown ubuntu:ubuntu /var/log/upstxtrader
```

### 5. Start Services

```bash
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start upstxtrader:*

# Check status
sudo supervisorctl status
```

### 6. Nginx Reverse Proxy

Create `/etc/nginx/sites-available/upstxtrader`:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

Enable site:
```bash
sudo ln -s /etc/nginx/sites-available/upstxtrader /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

---

## 📝 API Endpoints

### Dashboard Data
- `GET /api/dashboard` - Complete dashboard data
- `GET /api/market-data` - Spot price & VIX
- `GET /api/indicators` - Technical indicators
- `GET /api/position` - Current open position
- `GET /api/risk-status` - Risk management status
- `GET /api/strategy-status` - Strategy status
- `GET /api/performance` - Performance metrics
- `GET /api/trades` - Completed trades
- `GET /health` - Health check

---

## ⚠️ Risk Disclaimer

**IMPORTANT:** This trading system trades with real capital. Use with caution:

1. **Backtest extensively** before live trading
2. **Start with small capital** and scale gradually
3. **Understand the strategy** before deployment
4. **Monitor regularly** - don't leave unattended
5. **Set strict risk limits** and respect them
6. **Have a kill switch mechanism** ready
7. **Don't risk capital you can't afford to lose**

---

## 🔒 Security Best Practices

1. **Never commit `.env` files** with real credentials
2. **Use environment variables** for all secrets
3. **Secure API credentials** in production
4. **Enable VPS firewall** - only allow necessary ports
5. **Use HTTPS** for dashboard access
6. **Restrict API key permissions** in Upstox
7. **Enable audit logging** for all trades
8. **Regular backups** of state and logs

---

## 📋 Troubleshooting

### WebSocket Connection Fails
```
Check: Internet connectivity, Upstox API status, Firewall rules
Run: python -c "import websocket; print('OK')"
```

### High Slippage in Backtest
```
Adjust: config.backtest.slippage_percent (default 1%)
Reason: Market liquidity, order execution time
```

### No Signals Generated
```
Check: ORB not formed in first 15 minutes
Check: Filters blocking entry (VIX, ATR, macro)
Check: Time - no entry after 2:45 PM
```

### Dashboard Not Loading
```
Check: Port 8000 available
Run: netstat -an | grep 8000
Run: curl http://localhost:8000
```

---

## 📚 References

- [Upstox API Documentation](https://upstox.com/api)
- [NSE Trading Rules](https://www.nseindia.com)
- [Technical Analysis Guide](https://www.investopedia.com)

---

## 📄 License

Proprietary - For educational and authorized personal use only.

---

## 📞 Support

For issues and questions:
1. Check logs: `trading_system.log`
2. Review config parameters
3. Run backtest to validate strategy
4. Enable DEBUG logging for detailed output

---

**Last Updated:** March 3, 2026  
**Version:** 1.0.0  
**Python:** 3.11+
