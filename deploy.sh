#!/bin/bash

# Upstox Trading System Deployment Script
# Usage: sudo bash deploy.sh

set -e

echo "=================================="
echo "Upstox Trading System Deployment"
echo "=================================="

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   echo "This script must be run as root"
   exit 1
fi

# Configuration
APP_DIR="/opt/upstxtrader"
APP_USER="ubuntu"
PYTHON_VERSION="3.11"

echo "[1] Updating system packages..."
apt update
apt upgrade -y

echo "[2] Installing Python 3.11..."
apt install -y python${PYTHON_VERSION} python${PYTHON_VERSION}-venv python${PYTHON_VERSION}-dev

echo "[3] Installing system dependencies..."
apt install -y build-essential libssl-dev libffi-dev python3-dev
apt install -y nginx supervisor git

echo "[4] Creating application directory..."
mkdir -p $APP_DIR
chown -R $APP_USER:$APP_USER $APP_DIR

echo "[5] Creating virtual environment..."
cd $APP_DIR
python${PYTHON_VERSION} -m venv venv
chown -R $APP_USER:$APP_USER venv

echo "[6] Installing Python dependencies..."
source venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt

echo "[7] Creating log directory..."
mkdir -p /var/log/upstxtrader
chown -R $APP_USER:$APP_USER /var/log/upstxtrader

echo "[8] Setting up environment file..."
if [ ! -f "$APP_DIR/.env" ]; then
    cp .env.example .env
    chown $APP_USER:$APP_USER .env
    echo "⚠️  IMPORTANT: Edit .env with your Upstox credentials"
else
    echo "✓ .env file already exists"
fi

echo "[9] Installing systemd services..."
cp upstxtrader-trading.service /etc/systemd/system/
cp upstxtrader-dashboard.service /etc/systemd/system/
systemctl daemon-reload

echo "[10] Configuring Nginx..."
cat > /etc/nginx/sites-available/upstxtrader << EOF
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;
    }

    location /ws {
        proxy_pass http://127.0.0.1:8000/ws;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
EOF

# Enable site
if [ ! -L /etc/nginx/sites-enabled/upstxtrader ]; then
    ln -s /etc/nginx/sites-available/upstxtrader /etc/nginx/sites-enabled/
fi

# Remove default site
rm -f /etc/nginx/sites-enabled/default

# Test Nginx config
nginx -t

# Restart Nginx
systemctl restart nginx

echo "[11] Setting up firewall..."
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo ""
echo "=================================="
echo "✅ DEPLOYMENT COMPLETE"
echo "=================================="
echo ""
echo "📝 Next Steps:"
echo "1. Edit /opt/upstxtrader/.env with your credentials"
echo "2. Run: systemctl start upstxtrader-trading"
echo "3. Run: systemctl start upstxtrader-dashboard"
echo "4. Access dashboard at: http://<your-server-ip>"
echo ""
echo "📋 Service Management:"
echo "  Start:   systemctl start upstxtrader-trading upstxtrader-dashboard"
echo "  Stop:    systemctl stop upstxtrader-trading upstxtrader-dashboard"
echo "  Status:  systemctl status upstxtrader-trading upstxtrader-dashboard"
echo "  Logs:    journalctl -u upstxtrader-trading -f"
echo ""
echo "⚠️  IMPORTANT:"
echo "- Update .env with real Upstox API credentials"
echo "- Run backtests before live trading"
echo "- Monitor the system regularly"
echo "- Keep logs and backups"
echo ""
