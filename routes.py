"""
API routes for PDF Signing Service
Contains all FastAPI route definitions organized by functionality
"""

import asyncio
import io
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, File, UploadFile, HTTPException, Response, Depends
from fastapi.responses import JSONResponse, StreamingResponse

from sign_pdf import PDFSigner
from models import (
    SigningConfigUpdate,
    SigningConfigResponse,
    HealthResponse,
    RootResponse
)
from auth import require_api_key
from config_manager import (
    update_signing_config,
    save_config,
    load_config,
    get_sanitized_config
)
from logger import (
    log_request_start,
    log_request_complete,
    log_config_update
)

# Initialize logger
logger = logging.getLogger(__name__)

# Create API router
router = APIRouter()

# Global variables (will be set from main app)
signer: Optional[PDFSigner] = None
sign_lock = asyncio.Lock()


def set_global_dependencies(pdf_signer: PDFSigner, lock: asyncio.Lock):
    """Set global dependencies for routes"""
    global signer, sign_lock
    signer = pdf_signer
    sign_lock = lock


@router.get("/", response_model=RootResponse)
async def root():
    """Root endpoint - API information"""
    return RootResponse(
        service="PdfDigiSign API",
        version="1.0.0",
        status="running",
        endpoints={
            "POST /sign": "Sign a PDF document",
            "GET /health": "Health check",
            "GET /config": "Get signing configuration",
            "PUT /config/signing": "Update signing configuration",
            "GET /docs": "API documentation",
        }
    )


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    if signer is None:
        raise HTTPException(status_code=503, detail="PDF signer not initialized")

    try:
        # Check if certificate is still available
        if signer.cert_object is None:
            return JSONResponse(
                status_code=503,
                content=HealthResponse(
                    status="degraded",
                    certificate={"subject": "N/A", "valid_until": "N/A"},
                    timestamp=datetime.now().isoformat()
                ).dict()
            )

        return HealthResponse(
            status="healthy",
            certificate={
                "subject": signer.config["certificate"]["subject"],
                "valid_until": str(signer.cert_object.not_valid_after_utc)
            },
            timestamp=datetime.now().isoformat()
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=f"Health check failed: {str(e)}")


@router.post("/sign")
async def sign_pdf(
    file: UploadFile = File(..., description="PDF file to be signed"),
    api_key: str = Depends(require_api_key)
):
    """
    Sign a PDF document

    - **file**: PDF file to be digitally signed

    Returns the signed PDF document
    """
    if signer is None:
        raise HTTPException(status_code=503, detail="PDF signer not initialized")

    # Validate file type
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only PDF files are accepted."
        )

    try:
        request_id = f"{file.filename}_{datetime.now().strftime('%H%M%S_%f')}"
        logger.info(f"[REQUEST {request_id}] Received signing request")

        # Read the PDF file
        pdf_data = await file.read()

        if len(pdf_data) == 0:
            raise HTTPException(status_code=400, detail="Empty PDF file")

        if len(pdf_data) > 50 * 1024 * 1024:  # 50 MB limit
            raise HTTPException(
                status_code=413,
                detail="PDF file too large. Maximum size: 50 MB"
            )

        logger.info(f"[REQUEST {request_id}] PDF size: {len(pdf_data):,} bytes")

        # Log request start
        log_request_start(request_id, file.filename, len(pdf_data))

        # Sign the PDF with concurrency protection
        logger.info(f"[REQUEST {request_id}] Waiting for signing lock...")
        async with sign_lock:
            logger.info(f"[REQUEST {request_id}] Lock acquired, starting signing...")
            start_time = datetime.now()
            signed_data = signer.sign_pdf_bytes(pdf_data)
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            logger.info(f"[REQUEST {request_id}] Signing completed in {duration:.2f} seconds")

        # Generate output filename
        original_name = file.filename.rsplit('.pdf', 1)[0]
        output_filename = f"{original_name}_signed.pdf"

        logger.info(f"[REQUEST {request_id}] Successfully signed: {file.filename} -> {output_filename}")

        # Log successful completion
        log_request_complete(request_id, file.filename, True, duration)

        # Return the signed PDF as a downloadable response
        return StreamingResponse(
            io.BytesIO(signed_data),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{output_filename}"',
                "Content-Length": str(len(signed_data)),
                "X-Original-Filename": file.filename,
                "X-Signed-Filename": output_filename,
                "X-Original-Size": str(len(pdf_data)),
                "X-Signed-Size": str(len(signed_data))
            }
        )

    except HTTPException as he:
        # Log failed request with HTTP exception
        duration = 0.0
        if 'start_time' in locals():
            duration = (datetime.now() - start_time).total_seconds()
        log_request_complete(request_id, file.filename, False, duration, str(he.detail))
        raise
    except Exception as e:
        # Log failed request with general exception
        duration = 0.0
        if 'start_time' in locals():
            duration = (datetime.now() - start_time).total_seconds()
        log_request_complete(request_id, file.filename, False, duration, str(e))
        logger.error(f"Signing failed for {file.filename}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"PDF signing failed: {str(e)}"
        )


@router.get("/config")
async def get_config(
    api_key: str = Depends(require_api_key)
):
    """
    Get current signing configuration (without sensitive data)
    """
    if signer is None:
        raise HTTPException(status_code=503, detail="PDF signer not initialized")

    try:
        return get_sanitized_config(signer.config)
    except Exception as e:
        logger.error(f"Failed to retrieve config: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/config/signing", response_model=SigningConfigResponse)
async def update_signing_config_route(
    config_update: SigningConfigUpdate,
    api_key: str = Depends(require_api_key)
):
    """
    Update signing configuration

    Updates signature position, reason, location and font size settings.
    Only the specified fields will be updated.
    """
    if signer is None:
        raise HTTPException(status_code=503, detail="PDF signer not initialized")

    try:
        # Load current config
        current_config = load_config()

        # Convert Pydantic model to dict for easier processing
        update_dict = config_update.dict(exclude_unset=True)

        # Apply updates
        updated = update_signing_config(current_config, update_dict)

        if not updated:
            return SigningConfigResponse(
                message="No valid configuration updates provided",
                signing={
                    "signature_position": current_config["signing"]["signature_position"],
                    "signature_reason": current_config["signing"]["signature_reason"],
                    "signature_location": current_config["signing"]["signature_location"],
                    "signature_appearance": current_config["signing"]["signature_appearance"]
                }
            )

        # Save updated config
        save_config(current_config)
        logger.info("Signing configuration updated successfully")

        # Log config update
        log_config_update(True, update_dict)

        # Return updated configuration
        return SigningConfigResponse(
            message="Configuration updated successfully",
            signing={
                "signature_position": current_config["signing"]["signature_position"],
                "signature_reason": current_config["signing"]["signature_reason"],
                "signature_location": current_config["signing"]["signature_location"],
                "signature_appearance": current_config["signing"]["signature_appearance"]
            }
        )

    except HTTPException:
        # Log failed config update
        log_config_update(False, update_dict)
        raise
    except Exception as e:
        # Log failed config update
        log_config_update(False, update_dict)
        logger.error(f"Failed to update signing config: {e}")
        raise HTTPException(status_code=500, detail=f"Configuration update failed: {str(e)}")
