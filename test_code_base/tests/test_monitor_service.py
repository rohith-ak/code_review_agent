"""
Unit tests for MonitorService.
"""
import unittest
from datetime import datetime
from services.monitor_service import MonitorService
from models.service_status import ServiceStatus


class TestMonitorService(unittest.TestCase):
    """Test cases for MonitorService."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.monitor = MonitorService()
        self.sample_status = ServiceStatus(
            service_name="Test Service",
            status="online",
            last_ping=datetime.now(),
            average_latency=50.0
        )
    
    def test_update_status(self):
        """Test updating service status."""
        result = self.monitor.update_status(self.sample_status)
        self.assertIn("message", result)
        self.assertEqual(result["service"].service_name, "Test Service")
    
    def test_get_status(self):
        """Test retrieving service status."""
        self.monitor.update_status(self.sample_status)
        status = self.monitor.get_status("Test Service")
        self.assertIsNotNone(status)
        self.assertEqual(status.service_name, "Test Service")
    
    def test_get_status_not_found(self):
        """Test retrieving non-existent service."""
        status = self.monitor.get_status("Non-existent Service")
        self.assertIsNone(status)
    
    def test_get_all_services(self):
        """Test getting all services."""
        self.monitor.update_status(self.sample_status)
        services = self.monitor.get_all_services()
        self.assertEqual(len(services), 1)
    
    def test_get_service_count(self):
        """Test service count."""
        self.assertEqual(self.monitor.get_service_count(), 0)
        self.monitor.update_status(self.sample_status)
        self.assertEqual(self.monitor.get_service_count(), 1)
    
    def test_get_online_services(self):
        """Test getting online services."""
        self.monitor.update_status(self.sample_status)
        
        offline_status = ServiceStatus(
            service_name="Offline Service",
            status="offline",
            last_ping=datetime.now(),
            average_latency=0.0
        )
        self.monitor.update_status(offline_status)
        
        online = self.monitor.get_online_services()
        self.assertEqual(len(online), 1)
        self.assertEqual(online[0].service_name, "Test Service")
    
    def test_clear_all_statuses(self):
        """Test clearing all statuses."""
        self.monitor.update_status(self.sample_status)
        self.monitor.clear_all_statuses()
        self.assertEqual(self.monitor.get_service_count(), 0)


if __name__ == "__main__":
    unittest.main()
