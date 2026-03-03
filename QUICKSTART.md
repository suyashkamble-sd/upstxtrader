# Quick Start Guide

## Installation (5 minutes)

### Step 1: Setup Environment
```bash
# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Configure Credentials
```bash
# Copy environment template
cp .env.example .env

# Edit .env and add your Upstox API credentials
# UPSTOX_API_KEY=xxx
# UPSTOX_API_SECRET=xxx
# UPSTOX_ACCESS_TOKEN=xxx
```

### Step 3: Get OAuth Token
```bash
python -c "
from auth import get_auth
auth = get_auth()
print(auth.get_authorization_url())
"
# Open the URL, login, copy auth code
# Execute: auth.exchange_code_for_token(code)
```

---

## Running the System

### Option 1: Live Trading
```bash
python main.py
```
Dashboard available at: `http://localhost:8000`

### Option 2: Backtest
```bash
python backtest_example.py
```

### Option 3: Dashboard Only
```bash
python -m uvicorn web.app:app --reload
```

---

## Key Files

| File | Purpose |
|------|---------|
| `main.py` | Main trading loop |
| `strategy_engine.py` | ORB strategy logic |
| `config.py` | All configuration |
| `web/app.py` | FastAPI backend |
| `web/templates/dashboard.html` | Dashboard UI |

---

## Configuration Examples

### Enable VIX Filter Only
```python
# config.py
class Config:
    volatility_filter.atr_min_threshold = False
    volatility_filter.vix_max = 22.0
    volatility_filter.vix_min = 11.0
```

### Change Risk Parameters
```python
# config.py
risk.capital = 100000  # ₹100k
risk.risk_per_trade = 0.10  # 10%
risk.max_daily_loss = 10000  # ₹10k
risk.max_trades_per_day = 5
```

### Modify ORB Period
```python
# config.py
strategy.orb_minutes = 30  # 30-minute ORB
```

---

## Testing

### Test Data Handler Connection
```python
from data_handler import get_data_handler
dh = get_data_handler()
dh.connect_websocket([
    "NSE_INDEX|Nifty 50",
    "NSE_INDEX|India VIX"
])
```

### Test Indicators
```python
from indicator_engine import get_indicator_engine
import pandas as pd

ie = get_indicator_engine()
df = pd.DataFrame({
    'close': [100, 101, 102, 103],
    'high': [101, 102, 103, 104],
    'low': [99, 100, 101, 102],
    'volume': [1000, 1000, 1000, 1000]
})
indicators = ie.calculate_indicators("TEST", df)
print(indicators)
```

### Test Risk Manager
```python
from risk_manager import get_risk_manager

rm = get_risk_manager()
print(rm.can_trade())  # Check if trading allowed
print(rm.get_status())  # Get risk status
```

---

## Dashboard API

### Get Real-time Data
```bash
curl http://localhost:8000/api/dashboard
```

### Get Market Data
```bash
curl http://localhost:8000/api/market-data
```

### Get Position
```bash
curl http://localhost:8000/api/position
```

### Get Performance
```bash
curl http://localhost:8000/api/performance
```

---

## Logging

All activities logged to: `trading_system.log`

### Change Log Level
```python
# In logger.py or config
config.log.log_level = "DEBUG"  # More verbose
```

### View Logs
```bash
# Real-time following
tail -f trading_system.log

# Last 100 lines
tail -100 trading_system.log

# Search for trades
grep "TRADE:" trading_system.log
```

---

## Database/State

System maintains state in: `trading_state.json`

Contains:
- Open positions
- Daily P&L
- Trade history
- Last update timestamp

---

## Troubleshooting

### WebSocket Not Connecting
```python
# Test WebSocket
import websocket
ws = websocket.create_connection("wss://api.upstox.com/v2/feed/websocket")
print(ws.recv())
```

### API Authentication Failed
```python
# Check token validity
from auth import get_auth
auth = get_auth()
print(auth.is_token_valid())
```

### Strategy Not Generating Signals
```python
from strategy_engine import get_strategy_engine
se = get_strategy_engine()
print(se.get_strategy_status())  # Check ORB, time, etc
```

### Dashboard Not Loading
```bash
# Check if port is available
netstat -an | grep 8000

# Restart FastAPI
pkill -f "uvicorn"
python -m uvicorn web.app:app
```

---

## Performance Tips

1. **Reduce refresh rate** if CPU usage high
   ```python
   config.dashboard.refresh_interval = 5000  # 5s instead of 2s
   ```

2. **Limit candle history**
   ```python
   config.indicator.historical_candles = 50  # Instead of 100
   ```

3. **Use paper trading** before live
   ```python
   from config import TradingMode
   config.mode = TradingMode.PAPER
   ```

---

## Production Checklist

- [ ] Tested strategy on historical data
- [ ] Run 1-2 weeks of backtests
- [ ] Verified all risk parameters
- [ ] Tested WebSocket reconnection
- [ ] Dashboard accessible remotely
- [ ] Logging working correctly
- [ ] VPS deployed and running
- [ ] Firewall configured
- [ ] Backup system in place
- [ ] Monitor system resources
- [ ] Have emergency kill switch ready

---

## Useful Commands

```bash
# Install in development mode
pip install -e .

# Run specific test
python -m pytest tests/test_strategy.py

# Generate requirement
pip freeze > requirements.txt

# Check code style
python -m pylint *.py

# Format code
python -m black --line-length 100 *.py
```

---

## Emergency Stop

If something goes wrong:

```bash
# Kill main process
pkill -f "python main.py"

# Kill dashboard
pkill -f "uvicorn"

# Close all WebSocket connections
pkill -f "websocket"

# Check system status
ps aux | grep python
```

---

## Support

- Check logs: `trading_system.log`
- Review config: `config.py`
- Test components individually
- Run backtest for validation
- Enable DEBUG logging
- Check Upstox API status

---

**Ready to trade!** 🚀
