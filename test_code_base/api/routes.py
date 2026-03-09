"""
API routes and endpoints.
"""
from fastapi import FastAPI, HTTPException
from typing import List
from models.service_status import ServiceStatus, ServiceStatusResponse
from services.monitor_service import MonitorService

# Initialize monitor service
monitor_service = MonitorService()


def register_routes(app: FastAPI):
    """Register all API routes with the FastAPI app."""
    
    @app.get("/")
    def health_check():
        """Simple health check endpoint"""
        return {"status": "API is running"}
    
    @app.post("/status", response_model=ServiceStatusResponse)
    def update_status(service_status: ServiceStatus):
        """
        Update or create a service status.
        Accepts a ServiceStatus object and stores it in memory.
        """
        result = monitor_service.update_status(service_status)
        return result
    
    @app.get("/status/{service_name}", response_model=ServiceStatus)
    def get_status(service_name: str):
        """
        Retrieve the latest status for a specific service.
        Raises 404 if service is not found.
        """
        status = monitor_service.get_status(service_name)
        
        if status is None:
            raise HTTPException(
                status_code=404,
                detail=f"Service '{service_name}' not found in monitoring system"
            )
        
        return status
    
    @app.get("/dashboard", response_model=List[ServiceStatus])
    def get_dashboard():
        """
        Returns a list of all services currently being monitored.
        """
        return monitor_service.get_all_services()
    
    @app.get("/stats")
    def get_stats():
        """
        Get monitoring statistics.
        """
        all_services = monitor_service.get_all_services()
        online_services = monitor_service.get_online_services()
        
        return {
            "total_services": len(all_services),
            "online_services": len(online_services),
            "offline_services": len([s for s in all_services if s.status == "offline"]),
            "maintenance_services": len([s for s in all_services if s.status == "maintenance"])
        }
    
    @app.delete("/status/{service_name}")
    def delete_status(service_name: str):
        """
        Remove a service from monitoring.
        """
        if service_name not in monitor_service.service_statuses:
            raise HTTPException(
                status_code=404,
                detail=f"Service '{service_name}' not found"
            )
        
        del monitor_service.service_statuses[service_name]
        return {"message": f"Service '{service_name}' removed from monitoring"}
