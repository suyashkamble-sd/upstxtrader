/**
 * Upstox Trading Dashboard - Real-time WebSocket Dashboard
 */

class TradingDashboard {
    constructor() {
        this.apiUrl = 'http://localhost:8000/api';
        this.refreshInterval = 2000; // milliseconds
        this.charts = {};
        this.init();
    }

    init() {
        console.log('Initializing Trading Dashboard...');
        this.setupCharts();
        this.startRefresh();
        this.updateTime();
        setInterval(() => this.updateTime(), 1000);
    }

    setupCharts() {
        // Equity Curve Chart
        const equityCtx = document.getElementById('equityChart');
        if (equityCtx) {
            this.charts.equity = new Chart(equityCtx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [{
                        label: 'Equity Curve',
                        data: [],
                        borderColor: '#4CAF50',
                        backgroundColor: 'rgba(76, 175, 80, 0.1)',
                        tension: 0.1,
                        fill: true,
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            position: 'top',
                        },
                        title: {
                            display: true,
                            text: 'Equity Curve'
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: false,
                        }
                    }
                }
            });
        }

        // P&L Chart
        const pnlCtx = document.getElementById('pnlChart');
        if (pnlCtx) {
            this.charts.pnl = new Chart(pnlCtx, {
                type: 'bar',
                data: {
                    labels: [],
                    datasets: [{
                        label: 'Trade P&L',
                        data: [],
                        backgroundColor: (context) => {
                            return context.parsed.y > 0 ? '#4CAF50' : '#f44336';
                        },
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            position: 'top',
                        },
                        title: {
                            display: true,
                            text: 'Trade P&L'
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                        }
                    }
                }
            });
        }
    }

    startRefresh() {
        this.refresh();
        setInterval(() => this.refresh(), this.refreshInterval);
    }

    async refresh() {
        try {
            const response = await fetch(`${this.apiUrl}/dashboard`);
            if (!response.ok) {
                this.setStatus('error', 'API Error');
                return;
            }

            const data = await response.json();
            this.updateDashboard(data);
            this.setStatus('connected', 'Connected');
        } catch (error) {
            console.error('Error fetching dashboard data:', error);
            this.setStatus('error', 'Connection Error');
        }
    }

    updateDashboard(data) {
        // Update market data
        this.updateElement('spotPrice', `₹${data.market.spot_price?.toFixed(2) || '--'}`);
        this.updateElement('vixPrice', `${data.market.vix?.toFixed(2) || '--'}`);
        this.updateElement('updateStatus', data.market.last_update);

        // Update indicators
        if (data.indicators) {
            this.updateElement('ema5', data.indicators.ema_5?.toFixed(2) || '--');
            this.updateElement('ema20', data.indicators.ema_20?.toFixed(2) || '--');
            this.updateElement('vwap', data.indicators.vwap?.toFixed(2) || '--');
            this.updateElement('atr', data.indicators.atr?.toFixed(2) || '--');
            this.updateElement('atrMean', data.indicators.atr_mean?.toFixed(2) || '--');
        }

        // Update strategy status
        if (data.strategy) {
            this.updateElement('orbFormed', data.strategy.orb_formed ? 'Yes' : 'No');
            this.updateElement('orbHigh', data.strategy.orb_high?.toFixed(2) || '--');
            this.updateElement('orbLow', data.strategy.orb_low?.toFixed(2) || '--');
            this.updateElement('currentTime', data.strategy.current_time || '--');
            const tradingStatus = data.strategy.trading_stopped ? '🔴 Stopped' : '🟢 Active';
            this.updateElement('tradingStatus', tradingStatus);
        }

        // Update position
        this.updatePosition(data.position);

        // Update risk status
        if (data.risk) {
            const dailyLossUsed = data.risk.daily_loss?.toFixed(0) || 0;
            const maxDailyLoss = data.risk.max_daily_loss || 5000;
            this.updateElement('dailyLoss', `₹${dailyLossUsed} / ₹${maxDailyLoss}`);
            
            const killSwitch = data.risk.kill_switch_active ? '🔴 ON' : '🟢 OFF';
            this.updateElement('killSwitch', killSwitch);
            
            const trades = data.risk.trades_today || 0;
            const maxTrades = data.risk.max_trades || 2;
            this.updateElement('tradesCount', `${trades} / ${maxTrades}`);
            
            const consLosses = data.risk.consecutive_losses || 0;
            const conLossLimit = data.risk.consecutive_loss_limit || 3;
            this.updateElement('consLosses', `${consLosses} / ${conLossLimit}`);
            
            const capital = data.risk.capital || 50000;
            this.updateElement('capital', `₹${capital.toLocaleString('en-IN')}`);
        }

        // Update performance
        if (data.performance) {
            this.updateElement('totalTrades', data.performance.total_trades || 0);
            const winRate = data.performance.win_rate ? data.performance.win_rate.toFixed(2) : '--';
            this.updateElement('winRate', `${winRate}%`);
            
            const netPnl = data.performance.net_pnl?.toFixed(0) || 0;
            const pnlElement = document.getElementById('netPnl');
            if (pnlElement) {
                pnlElement.textContent = `₹${netPnl}`;
                pnlElement.style.color = netPnl >= 0 ? '#4CAF50' : '#f44336';
            }
            
            const maxDD = data.performance.max_drawdown?.toFixed(0) || 0;
            this.updateElement('maxDrawdown', `₹${maxDD}`);
            
            const profitFactor = data.performance.profit_factor?.toFixed(2) || '--';
            this.updateElement('profitFactor', profitFactor);
        }

        // Update last update time
        this.updateElement('lastUpdate', new Date(data.timestamp).toLocaleTimeString());
    }

    updatePosition(positionData) {
        const container = document.getElementById('positionContainer');
        if (!container) return;

        if (!positionData.open || !positionData.positions || positionData.positions.length === 0) {
            container.innerHTML = '<p class="no-position">No open positions</p>';
            return;
        }

        let html = '';
        positionData.positions.forEach(pos => {
            const pnlColor = pos.pnl >= 0 ? '#4CAF50' : '#f44336';
            html += `
                <div class="position-card" style="border-left: 4px solid ${pnlColor}">
                    <div class="position-header">
                        <h3>${pos.instrument} ${pos.side}</h3>
                        <span class="position-pnl" style="color: ${pnlColor}">
                            ₹${pos.pnl?.toFixed(2) || 0} (${pos.profit_percent?.toFixed(2) || 0}%)
                        </span>
                    </div>
                    <div class="position-details">
                        <div class="detail-row">
                            <span class="label">Entry Price:</span>
                            <span class="value">₹${pos.entry_price?.toFixed(2) || '--'}</span>
                        </div>
                        <div class="detail-row">
                            <span class="label">Current Price:</span>
                            <span class="value">₹${pos.current_price?.toFixed(2) || '--'}</span>
                        </div>
                        <div class="detail-row">
                            <span class="label">Stop Loss:</span>
                            <span class="value">₹${pos.stop_loss?.toFixed(2) || '--'}</span>
                        </div>
                        <div class="detail-row">
                            <span class="label">Quantity:</span>
                            <span class="value">${pos.contracts || '--'}</span>
                        </div>
                    </div>
                </div>
            `;
        });

        if (positionData.total_pnl !== undefined) {
            const totalColor = positionData.total_pnl >= 0 ? '#4CAF50' : '#f44336';
            html += `
                <div class="position-summary" style="color: ${totalColor}">
                    <strong>Total Position P&L: ₹${positionData.total_pnl.toFixed(2)}</strong>
                </div>
            `;
        }

        container.innerHTML = html;
    }

    updateElement(id, value) {
        const element = document.getElementById(id);
        if (element) {
            element.textContent = value;
        }
    }

    setStatus(type, message) {
        const statusEl = document.getElementById('status');
        if (statusEl) {
            statusEl.textContent = message;
            statusEl.className = `status-badge status-${type}`;
        }
    }

    updateTime() {
        const now = new Date();
        const timeStr = now.toLocaleTimeString('en-IN');
        this.updateElement('time', timeStr);
    }
}

// Initialize dashboard when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.dashboard = new TradingDashboard();
});
