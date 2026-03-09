"""
Unit tests for helper utilities.
"""
import unittest
from datetime import datetime
from utils.helpers import (
    calculate_uptime_percentage,
    validate_service_name,
    calculate_average,
    sanitize_string
)


class TestHelpers(unittest.TestCase):
    """Test cases for helper functions."""
    
    def test_calculate_uptime_percentage(self):
        """Test uptime percentage calculation."""
        result = calculate_uptime_percentage(100, 95)
        self.assertEqual(result, 95.0)
    
    def test_calculate_uptime_percentage_zero_total(self):
        """Test uptime with zero total checks."""
        result = calculate_uptime_percentage(0, 0)
        self.assertEqual(result, 0.0)
    
    def test_validate_service_name_valid(self):
        """Test valid service name."""
        self.assertTrue(validate_service_name("Valid Service"))
    
    def test_validate_service_name_empty(self):
        """Test empty service name."""
        self.assertFalse(validate_service_name(""))
    
    def test_validate_service_name_too_long(self):
        """Test service name that is too long."""
        long_name = "a" * 101
        self.assertFalse(validate_service_name(long_name))
    
    def test_calculate_average(self):
        """Test average calculation."""
        values = [10.0, 20.0, 30.0]
        result = calculate_average(values)
        self.assertEqual(result, 20.0)
    
    def test_calculate_average_empty_list(self):
        """Test average with empty list."""
        result = calculate_average([])
        self.assertEqual(result, 0.0)
    
    def test_sanitize_string(self):
        """Test string sanitization."""
        dirty = "<script>alert('test')&</script>"
        clean = sanitize_string(dirty)
        self.assertNotIn("<", clean)
        self.assertNotIn(">", clean)
        self.assertNotIn("&", clean)


if __name__ == "__main__":
    unittest.main()
