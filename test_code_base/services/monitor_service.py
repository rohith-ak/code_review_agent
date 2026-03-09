"""
Service monitoring and health check logic.
"""
from typing import Dict, List, Optional
from datetime import datetime
from models.service_status import ServiceStatus
from utils.helpers import log_message, calculate_uptime_percentage


class MonitorService:
    """Service class for monitoring agent health."""
    
    def __init__(self):
        self.service_statuses: Dict[str, ServiceStatus] = {}
        self.service_history: Dict[str, List[ServiceStatus]] = {}
        self.max_history_size = 100
    
    def update_status(self, service_status: ServiceStatus) -> Dict:
        """
        Update or create a service status.
        
        Args:
            service_status: ServiceStatus object to update
            
        Returns:
            Dict with success message and service data
        """
        service_name = service_status.service_name
        
        # Store current status
        self.service_statuses[service_name] = service_status
        
        # Maintain history
        if service_name not in self.service_history:
            self.service_history[service_name] = []
        
        self.service_history[service_name].append(service_status)
        
        # Limit history size
        if len(self.service_history[service_name]) > self.max_history_size:
            self.service_history[service_name].pop(0)
        
        log_message("INFO", f"Status updated for service: {service_name}")
        
        return {
            "message": f"Status for '{service_name}' updated successfully",
            "service": service_status
        }
    
    def get_status(self, service_name: str) -> Optional[ServiceStatus]:
        """
        Retrieve the latest status for a specific service.
        
        Args:
            service_name: Name of the service to retrieve
            
        Returns:
            ServiceStatus if found, None otherwise
        """
        return self.service_statuses.get(service_name)
    
    def get_all_services(self) -> List[ServiceStatus]:
        """
        Get all monitored services.
        
        Returns:
            List of all ServiceStatus objects
        """
        return list(self.service_statuses.values())
    
    def get_service_count(self) -> int:
        """Get total number of monitored services."""
        return len(self.service_statuses)
    
    def get_online_services(self) -> List[ServiceStatus]:
        """Get all services with 'online' status."""
        return [s for s in self.service_statuses.values() if s.status == "online"]
    
    def clear_all_statuses(self):
        """Clear all service statuses and history."""
        self.service_statuses.clear()
        self.service_history.clear()
        log_message("INFO", "All service statuses cleared")
