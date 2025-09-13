"""
Error Tracker for Local Monitoring
Simple error tracking that works without AWS dependencies
"""

import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class ErrorContext:
    """Context information for errors"""
    
    def __init__(self, service_name: str, region: str = 'local', instance_id: str = 'local',
                 user_id: Optional[str] = None, action: Optional[str] = None,
                 error_code: Optional[str] = None, correlation_id: Optional[str] = None,
                 error_metadata: Optional[Dict[str, Any]] = None, tags: Optional[list] = None):
        self.service_name = service_name
        self.region = region
        self.instance_id = instance_id
        self.user_id = user_id
        self.action = action
        self.error_code = error_code
        self.correlation_id = correlation_id
        self.error_metadata = error_metadata or {}
        self.tags = tags or []
        self.timestamp = datetime.utcnow()

class ErrorTracker:
    """Simple error tracker for local monitoring"""
    
    def __init__(self):
        self.logger = logging.getLogger('error_tracker')
        
    def log_error(self, service_name: str, error_message: str, context: ErrorContext = None):
        """Log an error with context"""
        try:
            # Simple local logging - just log to console/file
            self.logger.error(f"[{service_name}] {error_message}")
            if context:
                self.logger.error(f"Context: {context.error_metadata}")
        except Exception as e:
            # Fallback to basic logging
            print(f"Error in error tracker: {e}")
            print(f"Original error: [{service_name}] {error_message}")
