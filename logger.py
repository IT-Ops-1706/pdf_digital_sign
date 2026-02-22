"""
Request logging utility for PDF Signing API
Logs requests to hourly files in logs/ directory
"""

import os
import json
from datetime import datetime
from typing import Dict, Any, Optional


def get_log_filename() -> str:
    """Generate hourly log filename (YYYY-MM-DD_HH.log)"""
    now = datetime.now()
    return f"{now.strftime('%Y-%m-%d_%H')}.log"


def log_request(log_data: Dict[str, Any]) -> None:
    """
    Log request data to hourly log file

    Args:
        log_data: Dictionary containing log information
    """
    try:
        # Ensure logs directory exists
        logs_dir = "logs"
        if not os.path.exists(logs_dir):
            os.makedirs(logs_dir)

        # Generate filename for current hour
        filename = get_log_filename()
        filepath = os.path.join(logs_dir, filename)

        # Add timestamp if not provided
        if 'timestamp' not in log_data:
            log_data['timestamp'] = datetime.now().isoformat()

        # Convert to JSON line
        log_line = json.dumps(log_data, default=str) + '\n'

        # Append to file
        with open(filepath, 'a', encoding='utf-8') as f:
            f.write(log_line)

    except Exception as e:
        # Don't let logging failures break the application
        print(f"Logging error: {e}")


def log_request_start(request_id: str, filename: str, file_size: int) -> None:
    """Log when a signing request starts"""
    log_request({
        'type': 'request_start',
        'request_id': request_id,
        'filename': filename,
        'file_size': file_size,
        'status': 'processing'
    })


def log_request_complete(
    request_id: str,
    filename: str,
    success: bool,
    processing_time: float,
    error_message: Optional[str] = None
) -> None:
    """Log when a signing request completes"""
    log_data = {
        'type': 'request_complete',
        'request_id': request_id,
        'filename': filename,
        'success': success,
        'processing_time_seconds': round(processing_time, 2),
        'status': 'success' if success else 'failed'
    }

    if error_message:
        log_data['error'] = error_message

    log_request(log_data)


def log_config_update(success: bool, changes: Optional[Dict[str, Any]] = None) -> None:
    """Log configuration updates"""
    log_data = {
        'type': 'config_update',
        'success': success,
        'status': 'success' if success else 'failed'
    }

    if changes:
        log_data['changes'] = changes

    log_request(log_data)
