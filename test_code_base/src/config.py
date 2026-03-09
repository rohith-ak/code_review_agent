"""
Application configuration settings.
"""
import os
from typing import Optional


class Config:
    """Configuration class for application settings."""
    
    def __init__(self):
        self.app_name = "The Guardian - Health Monitor API"
        self.description = "A service that tracks the status of different internal agents"
        self.version = "1.0.0"
        self.environment = os.getenv("ENV", "development")
        self.debug = self.environment == "development"
        self.host = os.getenv("HOST", "0.0.0.0")
        self.port = int(os.getenv("PORT", "8000"))
        self.log_level = os.getenv("LOG_LEVEL", "INFO")
        
        # Monitoring settings
        self.max_services = int(os.getenv("MAX_SERVICES", "100"))
        self.alert_threshold = float(os.getenv("ALERT_THRESHOLD", "1000.0"))
    
    def get_config_dict(self) -> dict:
        """Return configuration as dictionary."""
        return {
            "app_name": self.app_name,
            "version": self.version,
            "environment": self.environment,
            "debug": self.debug,
            "host": self.host,
            "port": self.port,
            "log_level": self.log_level,
            "max_services": self.max_services,
            "alert_threshold": self.alert_threshold
        }
    
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == "production"
