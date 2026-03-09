"""
The Guardian - Health Monitor API
Main application entry point.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from api.routes import register_routes
from src.config import Config


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    config = Config()
    
    app = FastAPI(
        title=config.app_name,
        description=config.description,
        version=config.version
    )
    
    # Register all API routes
    register_routes(app)
    
    return app


# Create the FastAPI app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn
    config = Config()
    uvicorn.run(
        "main:app",
        host=config.host,
        port=config.port,
        reload=config.debug
    )
