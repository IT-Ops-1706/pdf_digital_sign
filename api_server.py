"""
PDF Digital Signing API - Main FastAPI Application
Clean, modular FastAPI server using separate modules for organization
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from sign_pdf import PDFSigner
from routes import router, set_global_dependencies
from auth import set_global_signer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global signer instance (initialized once to reuse certificate)
signer: Optional[PDFSigner] = None

# Global signing lock to prevent concurrent access to USB token
sign_lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown lifecycle"""
    global signer
    try:
        logger.info("Initializing PDF signer...")
        signer = PDFSigner()
        signer.find_certificate()

        # Set global dependencies for routes
        set_global_dependencies(signer, sign_lock)
        set_global_signer(signer)

        logger.info("PDF signer initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize PDF signer: {e}")
        raise

    yield

    # Shutdown
    if signer:
        logger.info("Cleaning up PDF signer resources...")
        signer.cleanup()


# Initialize FastAPI app
app = FastAPI(
    title="PdfDigiSign API",
    description="Digital PDF Signing Service using USB Token with Bearer Authentication",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Add CORS middleware for cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this based on your security requirements
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the modular router
app.include_router(router)


def main():
    """Run the API server"""
    print("""
╔══════════════════════════════════════════════════════════════════╗
║                  PDF DIGITAL SIGNING API SERVER                   ║
╚══════════════════════════════════════════════════════════════════╝
    """)
    
    print("Starting server...")
    print("API Documentation: http://localhost:8005/docs")
    print("Health Check: http://localhost:8005/health")
    print("Configuration: http://localhost:8005/config")
    print("\nPress CTRL+C to stop the server\n")
    
    uvicorn.run(
        "api_server:app",
        host="127.0.0.1",
        port=8005,
        reload=False,  # Set to True for development
        log_level="info"
    )


if __name__ == "__main__":
    main()
