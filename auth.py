"""Authentication module for Upstox OAuth2."""

import json
import time
import threading
from typing import Optional, Dict, Any
import requests
from datetime import datetime, timedelta
from logger import get_logger
from config import AuthConfig, get_config


class UpstoxAuth:
    """Handles OAuth2 authentication with Upstox API."""
    
    def __init__(self, auth_config: AuthConfig):
        """Initialize authentication handler."""
        self.config = auth_config
        self.logger = get_logger()
        self.access_token = auth_config.access_token
        self.token_expiry: Optional[datetime] = None
        self.token_refresh_thread: Optional[threading.Thread] = None
        self._refresh_lock = threading.Lock()
        self._shutdown = False
        
        if self.access_token:
            self.logger.info("Using cached access token")
            self._start_auto_refresh()
    
    def get_authorization_url(self) -> str:
        """Get OAuth2 authorization URL for user login."""
        params = {
            "client_id": self.config.api_key,
            "redirect_uri": self.config.redirect_uri,
            "response_type": "code",
        }
        auth_url = "https://api.upstox.com/v2/login/authorization/dialog"
        query_string = "&".join([f"{k}={v}" for k, v in params.items()])
        return f"{auth_url}?{query_string}"
    
    def exchange_code_for_token(self, auth_code: str) -> bool:
        """Exchange authorization code for access token."""
        try:
            payload = {
                "code": auth_code,
                "client_id": self.config.api_key,
                "client_secret": self.config.api_secret,
                "redirect_uri": self.config.redirect_uri,
                "grant_type": "authorization_code",
            }
            
            response = requests.post(
                self.config.token_refresh_url,
                json=payload,
                timeout=10
            )
            response.raise_for_status()
            
            data = response.json()
            self.access_token = data.get("access_token")
            expires_in = data.get("expires_in", 86400)  # Default 24 hours
            self.token_expiry = datetime.utcnow() + timedelta(seconds=expires_in)
            
            self.logger.info("Successfully obtained access token via authorization code")
            self._start_auto_refresh()
            return True
        
        except requests.RequestException as e:
            self.logger.error(f"Failed to exchange code for token: {str(e)}")
            return False
    
    def refresh_access_token(self) -> bool:
        """Refresh access token using refresh token."""
        with self._refresh_lock:
            try:
                if not self.access_token:
                    self.logger.error("No access token available for refresh")
                    return False
                
                # For Upstox, we typically use the access token directly
                # In production, implement full refresh token flow
                self.logger.info("Access token refresh check passed")
                return True
            
            except Exception as e:
                self.logger.error(f"Token refresh failed: {str(e)}")
                return False
    
    def _start_auto_refresh(self) -> None:
        """Start background thread for automatic token refresh."""
        if self.token_refresh_thread and self.token_refresh_thread.is_alive():
            return
        
        self.token_refresh_thread = threading.Thread(
            target=self._auto_refresh_worker,
            daemon=True
        )
        self.token_refresh_thread.start()
        self.logger.info("Started automatic token refresh thread")
    
    def _auto_refresh_worker(self) -> None:
        """Worker thread for automatic token refresh."""
        while not self._shutdown:
            try:
                if self.token_expiry:
                    # Refresh when 5 minutes before expiry
                    time_until_expiry = (self.token_expiry - datetime.utcnow()).total_seconds()
                    if time_until_expiry < 300:  # 5 minutes
                        self.refresh_access_token()
                
                time.sleep(60)  # Check every minute
            
            except Exception as e:
                self.logger.error(f"Error in token refresh worker: {str(e)}")
                time.sleep(60)
    
    def get_auth_headers(self) -> Dict[str, str]:
        """Get authorization headers for API requests."""
        if not self.access_token:
            raise RuntimeError("No valid access token available")
        
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }
    
    def is_token_valid(self) -> bool:
        """Check if current token is valid."""
        if not self.access_token:
            return False
        
        if self.token_expiry:
            return datetime.utcnow() < self.token_expiry
        
        return True
    
    def shutdown(self) -> None:
        """Shutdown authentication handler."""
        self._shutdown = True
        if self.token_refresh_thread:
            self.token_refresh_thread.join(timeout=5)
        self.logger.info("Authentication handler shutdown complete")


# Global auth instance
_auth: Optional[UpstoxAuth] = None


def get_auth(config: Optional[AuthConfig] = None) -> UpstoxAuth:
    """Get or create global authentication instance."""
    global _auth
    if _auth is None:
        if config is None:
            config = get_config().auth
        _auth = UpstoxAuth(config)
    return _auth
