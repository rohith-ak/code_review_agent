"""
The Guardian - Health Monitor API
A lightweight service that tracks the status of different internal agents.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Dict, List

# Initialize FastAPI app
app = FastAPI(
    title="The Guardian - Health Monitor API",
    description="A service that tracks the status of different internal agents",
    version="1.0.0"
)

# In-memory storage for service statuses
service_statuses: Dict[str, "ServiceStatus"] = {}


# Pydantic Model for ServiceStatus
class ServiceStatus(BaseModel):
    """Model representing the status of a service/agent"""
    service_name: str
    status: str  # e.g., "online", "offline", "maintenance"
    last_ping: datetime
    average_latency: float = Field(ge=0, description="Average latency in milliseconds (must be non-negative)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "service_name": "Data Analytics Agent",
                "status": "online",
                "last_ping": "2026-03-09T12:00:00",
                "average_latency": 45.5
            }
        }


# Endpoints

@app.get("/")
def health_check():
    """Simple health check endpoint"""
    return {"status": "API is running"}


@app.post("/status")
def update_status(service_status: ServiceStatus):
    """
    Update or create a service status.
    Accepts a ServiceStatus object and stores it in memory.
    """
    service_statuses[service_status.service_name] = service_status
    return {
        "message": f"Status for '{service_status.service_name}' updated successfully",
        "service": service_status
    }


@app.get("/status/{service_name}")
def get_status(service_name: str):
    """
    Retrieve the latest status for a specific service.
    Raises 404 if service is not found.
    """
    if service_name not in service_statuses:
        raise HTTPException(
            status_code=404,
            detail=f"Service '{service_name}' not found in monitoring system"
        )
    
    return service_statuses[service_name]


@app.get("/dashboard")
def get_dashboard() -> List[ServiceStatus]:
    """
    Returns a list of all services currently being monitored.
    """
    return list(service_statuses.values())
