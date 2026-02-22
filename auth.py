"""
Authentication module for PDF Signing API
Handles Bearer token authentication and API key validation
"""

import logging
from typing import Optional
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from sign_pdf import PDFSigner

# Initialize logger
logger = logging.getLogger(__name__)

# Initialize security scheme for Bearer token authentication
bearer_scheme = HTTPBearer(auto_error=False)

# subject = SANDEEP LAXMAN CHAVAN
# serial_number = 6249B0B6
# sha1_hash = 3273A58058EEA11C78F4E6BB18AA08535FEAA925
# container_name = 1A43CB16-8930-4CCA-8E74-CD08C7404ECC
# email = 

def require_api_key(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)
) -> str:
    """
    Validate API key for authentication

    Args:
        credentials: HTTP Authorization credentials from request

    Returns:
        API key string if valid

    Raises:
        HTTPException: If authentication fails
    """
    if not credentials:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    if credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Invalid authentication scheme")

    # Get API key from config - use a global reference or fallback
    try:
        # Try to get from global signer instance (set by main app)
        global _global_signer
        if _global_signer and hasattr(_global_signer, 'config'):
            api_key = _global_signer.config.get("api_key", "")
        else:
            # Fallback: try to load from config file directly
            import json
            import os
            config_path = "config.json"
            if os.path.exists(config_path):
                with open(config_path, 'r') as f:
                    config = json.load(f)
                api_key = config.get("api_key", "")
            else:
                api_key = ""

        if not api_key:
            logger.warning("API key not configured in config.json")
            raise HTTPException(status_code=500, detail="API authentication not configured")

        if credentials.credentials != api_key:
            raise HTTPException(status_code=401, detail="Invalid API key")

        return credentials.credentials

    except Exception as e:
        logger.error(f"Authentication error: {e}")
        raise HTTPException(status_code=500, detail="Authentication service error")


# Global signer reference (set by main app)
_global_signer = None

def set_global_signer(signer_instance):
    """Set the global signer instance for authentication"""
    global _global_signer
    _global_signer = signer_instance
