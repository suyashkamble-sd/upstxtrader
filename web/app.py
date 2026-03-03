"""FastAPI web application for trading dashboard."""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any
from datetime import datetime
from pytz import timezone
import asyncio

from config import get_config
from logger import get_logger
from data_handler import get_data_handler
from indicator_engine import get_indicator_engine
from strategy_engine import get_strategy_engine
from risk_manager import get_risk_manager
from trailing_stop_manager import get_trailing_stop_manager
from performance_tracker import get_performance_tracker


app = FastAPI(title="Upstox Trading System", version="1.0.0")

# CORS middleware
origins = ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="web/static"), name="static")

# Initialize components
config = get_config()
logger = get_logger(config)
data_handler = get_data_handler()
indicator_engine = get_indicator_engine()
strategy_engine = get_strategy_engine()
risk_manager = get_risk_manager()
trailing_stop = get_trailing_stop_manager()
performance = get_performance_tracker()
ist = timezone('Asia/Kolkata')


@app.get("/")
async def root():
    """Serve dashboard HTML."""
    return FileResponse("web/templates/dashboard.html")


@app.get("/api/market-data")
async def get_market_data() -> Dict[str, Any]:
    """Get current market data."""
    return {
        "timestamp": datetime.now(ist).isoformat(),
        "spot_price": data_handler.spot_price,
        "vix": data_handler.vix_price,
        "last_update": "Live" if data_handler.market_data else "Not connected",
    }


@app.get("/api/position")
async def get_position() -> Dict[str, Any]:
    """Get current open position."""
    positions = trailing_stop.get_all_positions()
    
    if not positions:
        return {
            "open": False,
            "positions": [],
        }
    
    return {
        "open": True,
        "positions": list(positions.values()),
        "total_pnl": trailing_stop.get_total_pnl(),
    }


@app.get("/api/indicators")
async def get_indicators() -> Dict[str, Any]:
    """Get current technical indicators."""
    candles_df = data_handler.get_candles_df(config.market.nifty_spot_instrument)
    
    if candles_df.empty:
        return {
            "ema_5": None,
            "ema_20": None,
            "vwap": None,
            "atr": None,
            "atr_mean": None,
        }
    
    indicators = indicator_engine.calculate_indicators(
        config.market.nifty_spot_instrument,
        candles_df
    )
    
    return {
        "ema_5": indicators.get("ema_5"),
        "ema_20": indicators.get("ema_20"),
        "vwap": indicators.get("vwap"),
        "atr": indicators.get("atr"),
        "atr_mean": indicators.get("atr_mean"),
    }


@app.get("/api/strategy-status")
async def get_strategy_status() -> Dict[str, Any]:
    """Get strategy status."""
    status = strategy_engine.get_strategy_status()
    exit_check = strategy_engine.should_exit()
    
    return {
        **status,
        "should_exit": exit_check["should_exit"],
        "exit_reason": exit_check.get("reason"),
    }


@app.get("/api/risk-status")
async def get_risk_status() -> Dict[str, Any]:
    """Get risk management status."""
    return risk_manager.get_status()


@app.get("/api/performance")
async def get_performance() -> Dict[str, Any]:
    """Get performance metrics."""
    metrics = performance.get_metrics()
    drawdown = performance.get_drawdown()
    
    return {
        **metrics,
        **drawdown,
    }


@app.get("/api/trades")
async def get_trades() -> Dict[str, Any]:
    """Get completed trades."""
    trades = [t.to_dict() for t in performance.trades]
    
    return {
        "trades": trades,
        "total": len(trades),
    }


@app.get("/api/dashboard")
async def get_dashboard() -> Dict[str, Any]:
    """Get complete dashboard data."""
    market = await get_market_data()
    position = await get_position()
    indicators = await get_indicators()
    strategy = await get_strategy_status()
    risk = await get_risk_status()
    performance_data = await get_performance()
    
    return {
        "timestamp": datetime.now(ist).isoformat(),
        "market": market,
        "position": position,
        "indicators": indicators,
        "strategy": strategy,
        "risk": risk,
        "performance": performance_data,
    }


@app.get("/health")
async def health_check() -> Dict[str, Any]:
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now(ist).isoformat(),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=config.dashboard.host,
        port=config.dashboard.port,
        log_level="info"
    )
