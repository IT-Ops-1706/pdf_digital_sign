"""
Configuration management module for PDF Signing API
Handles configuration updates and validation
"""

import json
import logging
import os
from typing import Dict, Any
from fastapi import HTTPException
import dotenv

# Initialize logger
logger = logging.getLogger(__name__)


def update_signing_config(current_config: Dict[str, Any], update_dict: Dict[str, Any]) -> bool:
    """
    Update signing configuration with validation

    Args:
        current_config: Current configuration dictionary
        update_dict: Dictionary of updates to apply

    Returns:
        bool: True if any updates were applied
    """
    updated = False

    # Handle signature position updates
    if "signature_position" in update_dict:
        pos_update = update_dict["signature_position"]

        # Handle page: 0 means last page (-1 in endesive)
        if "page" in pos_update and pos_update["page"] is not None:
            page = pos_update["page"]
            if page == 0:
                current_config["signing"]["signature_position"]["page"] = -1  # Last page
            else:
                current_config["signing"]["signature_position"]["page"] = max(1, page)
            updated = True

        # Update position coordinates
        for coord in ["x", "y", "width", "height"]:
            if coord in pos_update and pos_update[coord] is not None:
                value = pos_update[coord]
                current_config["signing"]["signature_position"][coord] = value
                updated = True

    # Handle signature reason update
    if "signature_reason" in update_dict and update_dict["signature_reason"] is not None:
        reason = update_dict["signature_reason"]
        current_config["signing"]["signature_reason"] = reason.strip()
        updated = True

    # Handle signature location update
    if "signature_location" in update_dict and update_dict["signature_location"] is not None:
        location = update_dict["signature_location"]
        current_config["signing"]["signature_location"] = location.strip()
        updated = True

    # Handle signature appearance updates
    if "signature_appearance" in update_dict:
        appearance_update = update_dict["signature_appearance"]

        if "font_size" in appearance_update and appearance_update["font_size"] is not None:
            font_size = appearance_update["font_size"]
            current_config["signing"]["signature_appearance"]["font_size"] = font_size
            updated = True

    return updated


def save_config(config: Dict[str, Any], config_path: str = "config.json") -> None:
    """
    Save configuration to JSON file

    Args:
        config: Configuration dictionary to save
        config_path: Path to configuration file

    Raises:
        HTTPException: If saving fails
    """
    try:
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=2)
        logger.info("Configuration saved successfully")
    except Exception as e:
        logger.error(f"Failed to save configuration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to save configuration: {str(e)}")


def load_config(config_path: str = "config.json") -> Dict[str, Any]:
    """
    Load configuration from JSON file

    Args:
        config_path: Path to configuration file

    Returns:
        Configuration dictionary

    Raises:
        HTTPException: If loading fails
    """
    if not os.path.exists(config_path):
        raise HTTPException(status_code=500, detail="Configuration file not found")

    try:
        with open(config_path, 'r') as f:
            return json.load(f)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON in configuration file")
    except Exception as e:
        logger.error(f"Failed to load configuration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to load configuration: {str(e)}")


def get_sanitized_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return sanitized configuration (remove sensitive data)

    Args:
        config: Full configuration dictionary

    Returns:
        Sanitized configuration dictionary
    """
    return {
        "certificate": {
            "subject": config["certificate"]["subject"],
            "email": config["certificate"].get("email", "N/A")
        },
        "signing": {
            "signature_position": config["signing"]["signature_position"],
            "signature_reason": config["signing"]["signature_reason"],
            "signature_location": config["signing"]["signature_location"],
            "signature_appearance": config["signing"]["signature_appearance"]
        },
        "timestamp": {
            "enabled": config["timestamp"]["enabled"]
        }
    }
