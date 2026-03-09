"""
Helper utility functions.
"""
from datetime import datetime
from typing import List, Any


def log_message(level: str, message: str):
    """
    Log a message with timestamp.
    
    Args:
        level: Log level (INFO, WARNING, ERROR)
        message: Message to log
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")


def calculate_uptime_percentage(total_checks: int, successful_checks: int) -> float:
    """
    Calculate uptime percentage.
    
    Args:
        total_checks: Total number of health checks
        successful_checks: Number of successful checks
        
    Returns:
        Uptime percentage (0-100)
    """
    if total_checks == 0:
        return 0.0
    
    return (successful_checks / total_checks) * 100.0


def format_timestamp(dt: datetime) -> str:
    """
    Format datetime object to ISO string.
    
    Args:
        dt: Datetime object to format
        
    Returns:
        ISO formatted string
    """
    return dt.isoformat()


def validate_service_name(name: str) -> bool:
    """
    Validate service name format.
    
    Args:
        name: Service name to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not name or len(name) == 0:
        return False
    
    if len(name) > 100:
        return False
    
    return True


def calculate_average(values: List[float]) -> float:
    """
    Calculate average of a list of values.
    
    Args:
        values: List of numeric values
        
    Returns:
        Average value
    """
    if not values:
        return 0.0
    
    return sum(values) / len(values)


def sanitize_string(text: str) -> str:
    """
    Remove potentially harmful characters from string.
    
    Args:
        text: String to sanitize
        
    Returns:
        Sanitized string
    """
    return text.strip().replace("<", "").replace(">", "").replace("&", "")
