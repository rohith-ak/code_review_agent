"""
Service status models.
"""
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class ServiceStatus(BaseModel):
    """Model representing the status of a service/agent"""
    service_name: str = Field(..., description="Name of the service")
    status: str = Field(..., description="Status: online, offline, or maintenance")
    last_ping: datetime = Field(..., description="Timestamp of last ping")
    average_latency: float = Field(
        ge=0, 
        description="Average latency in milliseconds (must be non-negative)"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "service_name": "Data Analytics Agent",
                "status": "online",
                "last_ping": "2026-03-09T12:00:00",
                "average_latency": 45.5
            }
        }


class ServiceStatusResponse(BaseModel):
    """Response model for service status operations"""
    message: str
    service: ServiceStatus
    
    class Config:
        json_schema_extra = {
            "example": {
                "message": "Status for 'Data Analytics Agent' updated successfully",
                "service": {
                    "service_name": "Data Analytics Agent",
                    "status": "online",
                    "last_ping": "2026-03-09T12:00:00",
                    "average_latency": 45.5
                }
            }
        }
