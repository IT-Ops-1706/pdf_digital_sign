"""
Pydantic models for PDF Signing API
Request and response models for API endpoints
"""

from pydantic import BaseModel, Field
from typing import Optional


class SignaturePositionUpdate(BaseModel):
    page: Optional[int] = Field(None, description="Page number to sign (0 = last page, 1+ = specific page)")
    x: Optional[float] = Field(None, ge=0, description="X coordinate for signature position")
    y: Optional[float] = Field(None, ge=0, description="Y coordinate for signature position")
    width: Optional[float] = Field(None, ge=0, description="Width of signature box")
    height: Optional[float] = Field(None, ge=0, description="Height of signature box")


class SignatureAppearanceUpdate(BaseModel):
    font_size: Optional[float] = Field(None, ge=1, le=20, description="Font size for signature text (1-20)")


class SigningConfigUpdate(BaseModel):
    signature_position: Optional[SignaturePositionUpdate] = None
    signature_reason: Optional[str] = Field(None, min_length=1, description="Reason for signing")
    signature_location: Optional[str] = Field(None, min_length=1, description="Location of signing")
    signature_appearance: Optional[SignatureAppearanceUpdate] = None


class SigningConfigResponse(BaseModel):
    message: str
    signing: dict


class HealthResponse(BaseModel):
    status: str
    certificate: dict
    timestamp: str


class RootResponse(BaseModel):
    service: str
    version: str
    status: str
    endpoints: dict
