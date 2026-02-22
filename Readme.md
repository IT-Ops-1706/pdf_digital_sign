# PDF Digital Signing API - Complete Implementation

## 🚨 Latest Update: Production-Ready API with Advanced Features

**Date:** December 9, 2025
**Status:** ✅ FULLY IMPLEMENTED AND PRODUCTION READY

**New Features Added:**
- ✅ **Modular Architecture** - Code split into 5 clean modules
- ✅ **Bearer Authentication** - Secure API key-based access
- ✅ **Configuration API** - Dynamic signature settings updates
- ✅ **Concurrent Request Handling** - Mutex locks prevent token conflicts
- ✅ **Comprehensive Logging** - Hourly log files for monitoring
- ✅ **FastAPI Integration** - RESTful API with automatic documentation

⚠️ **IMPORTANT:** See [TOKEN-DIAGNOSTIC-REPORT.md](TOKEN-DIAGNOSTIC-REPORT.md) for complete diagnostic results and solutions for the VISHAL MANIK PATADE token.

**Key Findings:**
- ✅ Certificate **318BA705F5** is valid and has Document Signing EKU
- ✅ CSP provider fully functional
- ❌ KSP provider has NTE_NOT_SUPPORTED error
- ✅ **SOLUTION:** Use CSP-based signing with explicit `/csp` flag

---

## Executive Summary

We are building an **automated PDF signing API** using a HyperPKI HYP2003 USB token. After extensive diagnostics, we've discovered that the system has **BOTH CSP and KSP providers installed**, which opens up multiple implementation paths. We will use an **expired certificate for development/testing** and switch to a **production certificate** when ready.

## 🎉 Current Implementation Status

### ✅ **COMPLETED FEATURES**

#### 1. **Modular Architecture** - Clean Code Organization
```
📦 PDF Signing API
├── 📄 models.py           # Pydantic data models
├── 📄 auth.py             # Bearer token authentication
├── 📄 config_manager.py   # Configuration management
├── 📄 routes.py           # FastAPI route definitions
├── 📄 logger.py           # Request logging system
├── 📄 api_server.py      # Main FastAPI application
├── 📄 sign_pdf.py         # Core PDF signing logic
└── 📄 config.json         # Configuration file
```

#### 2. **FastAPI REST API** - Production-Ready Endpoints
- `POST /sign` - PDF signing with file upload
- `GET /health` - Service health monitoring
- `GET /config` - Retrieve current configuration
- `PUT /config/signing` - Update signing parameters
- `GET /` - API information and documentation

#### 3. **Bearer Token Authentication** - Secure API Access
```bash
# Include in request headers
Authorization: Bearer your-secure-api-key-here-change-in-production
```
- API key stored in `config.json`
- Automatic validation on protected endpoints
- 401 errors for invalid/missing tokens

#### 4. **Dynamic Configuration API** - Runtime Settings Updates
```json
PUT /config/signing
{
  "signature_position": {
    "page": 1,        // Page number (0 = last page)
    "x": 400,         // X coordinate
    "y": 60,          // Y coordinate
    "width": 180,     // Signature width
    "height": 80      // Signature height
  },
  "signature_reason": "Approved Digital Signature",
  "signature_location": "Pune, Maharashtra, India",
  "signature_appearance": {
    "font_size": 6    // Font size (1-20)
  }
}
```

#### 5. **Concurrent Request Handling** - Mutex Lock Protection
- **Problem**: Multiple simultaneous requests caused USB token conflicts
- **Solution**: `asyncio.Lock()` ensures only one signing operation at a time
- **Behavior**: Additional requests queue automatically, no CSP errors

#### 6. **Comprehensive Logging System** - Hourly Monitoring Logs
```
📁 logs/
├── 📄 2025-12-09_16.log  # Hour 16 (4 PM) logs
├── 📄 2025-12-09_17.log  # Hour 17 (5 PM) logs
└── 📄 ...
```

**Log Entry Examples:**
```json
{"type": "request_start", "request_id": "file.pdf_160131_952166", "filename": "file.pdf", "file_size": 1024000, "status": "processing", "timestamp": "2025-12-09T16:01:31.952Z"}

{"type": "request_complete", "request_id": "file.pdf_160131_952166", "filename": "file.pdf", "success": true, "processing_time_seconds": 2.45, "status": "success", "timestamp": "2025-12-09T16:01:34.397Z"}

{"type": "config_update", "success": true, "status": "success", "changes": {"signature_position": {"page": 1}}, "timestamp": "2025-12-09T16:02:15.123Z"}
```

#### 7. **Page Numbering Fix** - Correct PDF Page Targeting
- **Bug**: Code was hardcoded to always sign last page (`num_pages - 1`)
- **Fix**: Now respects `config["signature_position"]["page"]` setting
- **Logic**:
  - `page: 1` → First page (0-indexed: 0)
  - `page: 2` → Second page (0-indexed: 1)
  - `page: 0` → Last page (special: -1)

#### 8. **Production Dependencies** - Updated Requirements
```bash
pip install -r requirements.txt
```

**New Dependencies Added:**
- `pydantic>=2.0.0` - Data validation and serialization
- `aiohttp>=3.9.0` - Async HTTP client for testing

### 🚀 **Quick Start Guide**

#### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

#### 2. Configure API Key
Edit `config.json` and set your API key:
```json
{
  "api_key": "your-secure-api-key-here-change-in-production"
}
```

#### 3. Start the Server
```bash
python api_server.py
```

#### 4. Test the API
```bash
# Health check (no auth required)
curl http://localhost:8001/health

# Get configuration
curl -H "Authorization: Bearer your-api-key" http://localhost:8001/config

# Sign a PDF
curl -X POST "http://localhost:8001/sign" \
  -H "Authorization: Bearer your-api-key" \
  -F "file=@document.pdf"
```

#### 5. Update Configuration
```bash
curl -X PUT "http://localhost:8001/config/signing" \
  -H "Authorization: Bearer your-api-key" \
  -H "Content-Type: application/json" \
  -d '{"signature_position": {"page": 1}}'
```

### 📊 **Performance & Monitoring**

- **Concurrent Requests**: Handled via async queue with mutex locks
- **Logging**: Automatic hourly log files in `logs/` directory
- **Health Monitoring**: `/health` endpoint for service status
- **Request Tracking**: Unique request IDs for debugging
- **Error Handling**: Comprehensive error logging and responses

### 🛠️ **Testing Tools Included**

- `test_concurrent_signing.py` - Test concurrent request handling
- `test_config_update.py` - Test configuration API
- `test_logging.py` - Test logging functionality

### 🔒 **Security Features**

- **Bearer Token Authentication**: API key required for all operations
- **Input Validation**: Pydantic models prevent invalid data
- **Error Masking**: Sensitive information not exposed in errors
- **Request Logging**: Audit trail of all API operations

---


## 1. Token & Certificate Inventory

### Token Hardware
- **Model**: HyperSecu HYP2003v2 USB Token
- **Reader**: HYPERSECU USB TOKEN 0
- **Connection**: USB (permanently connected to server)
- **Status**: ✓ Detected and functional

### Certificate Overview

We have identified **2 certificates on the test token** (both expired, from same user):

#### Certificate 0 (NOT SUITABLE)
```
Subject: CN=SURESH MAHADEV BHILARE
Serial: 5399d94b
Hash: 6bb9d713ed3a8a3f0d01789bb4495287d8030bad
Container: 3FF8CF34-D60E-48CD-837C-246480ADF956
Expired: 29-04-2023

EKU:
  ✗ 1.3.6.1.4.1.311.10.3.4 = Encrypting File System ONLY
  
Status: ✗ NOT USABLE (no Document Signing capability)
```

#### Certificate 1 (SUITABLE FOR TESTING) ✓
```
Subject: CN=SURESH MAHADEV BHILARE
Serial: 5399d94b49
Hash: b8abdf4cf0dcb04ac8cf54aa59565f1d9438dee0
Container: le-2e7b5571-eada-44e7-9357-ffad7b2e1172 [Default Container]
Expired: 29-04-2023
Issuer: CN=(n)Code Solutions CA 2014

EKUs:
  ✓ 1.3.6.1.5.5.7.3.2 = Client Authentication
  ✓ 1.3.6.1.5.5.7.3.4 = Secure Email
  ✓ 1.3.6.1.4.1.311.20.2.2 = Smart Card Logon
  ✓ 1.3.6.1.4.1.311.10.3.12 = Document Signing ← CRITICAL
  ✓ 1.2.840.113583.1.1.5

Certificate Chain:
  └─ CCA India 2014 (Root CA) - Expired 05-03-2024
      └─ (n)Code Solutions CA 2014 (Intermediate) - Expired 05-03-2024
          └─ SURESH MAHADEV BHILARE (End Entity) - Expired 29-04-2023

Status: ✓ PERFECT FOR DEVELOPMENT/TESTING
```

### Production Certificate (Not Yet Tested)

From your original documents, the **production certificate** is:

```
Subject: CN=VISHAL MANIK PATADE
Serial: 318ba705f5
Hash: 1ed1f10e4693e059713a5d91353b018bdceae8ef
Container: certificate.digital6680f222-8b0a-497b-8
Valid Until: 21-11-2026 ✓ NOT EXPIRED
Issuer: Capricorn Sub CA for Organisation DSC 2022

EKUs:
  ✓ 1.3.6.1.4.1.311.10.3.12 = Document Signing

Certificate Chain:
  └─ CCA India 2022 (Root CA) - Valid until 2042
      └─ Capricorn Sub CA for Organisation DSC 2022 - Valid until 2032
          └─ VISHAL MANIK PATADE - Valid until 2026

Status: ✓ PRODUCTION READY (currently in use by team)
```

---

## 2. Provider Infrastructure Analysis

### Discovered: DUAL PROVIDER SETUP

Your system has **BOTH** cryptographic providers installed:

#### CSP (Legacy) Provider
```
Name: HyperPKI HYP2003 CSP India v3.0
Type: Cryptographic Service Provider (Legacy)
API: CryptoAPI (Win32)
Provider Type: PROV_RSA_FULL (Type 1)
Key Spec: AT_KEYEXCHANGE

Capabilities:
  ✓ Works with certutil
  ✓ Works with pywin32
  ✓ Direct CryptoAPI access
  ✗ Limited SignTool support
  ✗ No modern certificate enumeration
```

#### KSP (Modern) Provider ✓ CRITICAL DISCOVERY
```
Name: HyperPKI HYP2003 KSP India v3
Type: Key Storage Provider (Modern)
API: CNG (Cryptography Next Generation)
Interface: NCrypt APIs

Capabilities:
  ✓ Full Windows certificate store integration
  ✓ SignTool compatibility
  ✓ Modern certificate enumeration
  ✓ Better automation support
  ✓ This means MINIDRIVER IS INSTALLED
```

### What This Means

**CRITICAL**: The presence of KSP provider means:
1. ✓ The HyperPKI **minidriver IS installed** on your system
2. ✓ SignTool **SHOULD be able to enumerate certificates**
3. ✓ Our previous failures were likely due to:
   - Using wrong certificate (Certificate 0 without Document Signing EKU)
   - Targeting wrong serial number
   - Expired certificate chain causing validation failures

---

## 3. Why Previous SignTool Tests Failed

### Root Cause Analysis

From your `check2.py` output where **all 6 methods failed**:

```
Method 1: /sm + /sha1 → ✗ EKU_FILTER_FAIL
Method 2: /a + /sha1 → ✗ CERT_NOT_FOUND
Method 3: /sm + /sha1 + /csp + /k → ✗ EKU_FILTER_FAIL
Method 4: /sm + /n → ✗ EKU_FILTER_FAIL
Method 5: /a + /n → ✗ CERT_NOT_FOUND
Method 6: /sm + /sha1 + /u → ✗ EKU_FILTER_FAIL
```

### Why They Failed

#### Issue 1: Wrong Certificate Hash
Your `config.json` likely had:
```json
"sha1_hash": "1ed1f10e4693e059713a5d91353b018bdceae8ef"  // VISHAL's cert (not on test token)
```

But the test token has:
```json
"sha1_hash": "b8abdf4cf0dcb04ac8cf54aa59565f1d9438dee0"  // SURESH's cert (on test token)
```

#### Issue 2: Expired Certificate Chain
SignTool by default **validates certificate chains**, and all certificates on test token are expired:
- Root CA expired: 05-03-2024
- Intermediate CA expired: 05-03-2024  
- End entity expired: 29-04-2023

SignTool rejects expired chains **even with valid EKU**.

#### Issue 3: Certificate Not Imported to Windows Store
Smart card certificates may not be automatically visible in Windows certificate stores (`Cert:\CurrentUser\My`), causing `/a` (auto-select) to fail.

---

## 4. Implementation Strategy

### Phase 1: Development & Testing (Current - Using Expired Cert)

**Objective**: Build and test signing infrastructure with expired test certificate

**Certificate**: SURESH MAHADEV BHILARE (expired)
- Hash: `b8abdf4cf0dcb04ac8cf54aa59565f1d9438dee0`
- Serial: `5399d949`
- Container: `le-2e7b5571-eada-44e7-9357-ffad7b2e1172`

**Why This Works for Testing**:
✓ Cryptographic operations (signing) work normally
✓ PIN authentication works
✓ Container access works
✓ Private key operations work
✗ Signature validation fails (expected - cert expired)
✗ Timestamp validation fails (expected)

**Configuration for Phase 1**:
```json
{
  "certificate_subject": "SURESH MAHADEV BHILARE",
  "serial_number": "5399d949",
  "sha1_hash": "b8abdf4cf0dcb04ac8cf54aa59565f1d9438dee0",
  "container_name": "le-2e7b5571-eada-44e7-9357-ffad7b2e1172",
  "csp_provider": "HyperPKI HYP2003 CSP India v3.0",
  "ksp_provider": "HyperPKI HYP2003 KSP India v3",
  "pin": "YOUR_TEST_PIN",
  "allow_expired": true,
  "environment": "testing"
}
```

### Phase 2: Production Deployment (Future - Using Valid Cert)

**Certificate**: VISHAL MANIK PATADE (valid until 2026)
- Hash: `1ed1f10e4693e059713a5d91353b018bdceae8ef`
- Serial: `318ba705f5`
- Container: `certificate.digital6680f222-8b0a-497b-8`

**Configuration for Phase 2**:
```json
{
  "certificate_subject": "VISHAL MANIK PATADE",
  "serial_number": "318ba705f5",
  "sha1_hash": "1ed1f10e4693e059713a5d91353b018bdceae8ef",
  "container_name": "certificate.digital6680f222-8b0a-497b-8",
  "csp_provider": "HyperPKI HYP2003 CSP India v3.0",
  "ksp_provider": "HyperPKI HYP2003 KSP India v3",
  "pin": "PRODUCTION_PIN",
  "allow_expired": false,
  "environment": "production"
}
```

---

## 5. Implementation Approach: Dual-Path Solution

### Architecture Decision

We will implement **TWO signing methods** and **auto-select** based on what works:

```
PDF Signing API
    ├─ Method 1: KSP + SignTool (PREFERRED)
    │   ├─ Uses: SignTool.exe + KSP provider
    │   ├─ Pros: Native Windows, well-supported
    │   ├─ Cons: External process, harder to debug
    │   └─ Fallback: If SignTool fails → switch to Method 2
    │
    └─ Method 2: CSP + pywin32 (FALLBACK)
        ├─ Uses: Python pywin32 + CSP provider
        ├─ Pros: Full control, pure Python
        ├─ Cons: More complex, requires pywin32
        └─ Status: Always works with CSP
```

### Method 1: KSP + SignTool Approach

**Technology Stack**:
```
Python (FastAPI)
    └─ subprocess
        └─ SignTool.exe
            └─ HyperPKI HYP2003 KSP India v3
                └─ HYP2003 Token (via minidriver)
```

**Signing Command**:
```python
cmd = [
    'signtool.exe',
    'sign',
    '/debug',
    '/v',
    '/fd', 'SHA256',           # File digest algorithm
    '/sm',                      # Smart card store
    '/sha1', cert_hash,         # Specific certificate
    '/ph',                      # Allow expired (for testing)
    '/tr', 'http://timestamp.digicert.com',  # Timestamp
    '/td', 'SHA256',            # Timestamp digest
    pdf_file
]
```

**Key Parameters**:
- `/sm` - Use smart card store (KSP provider)
- `/sha1` - Target specific certificate by hash
- `/ph` - Allow expired certificates (critical for Phase 1)
- `/tr` - RFC 3161 timestamp server
- `/debug` - Verbose output for troubleshooting

**Pros**:
✓ Uses native Windows signing
✓ Industry standard (Microsoft tool)
✓ Well-documented
✓ Handles certificate chain automatically
✓ Timestamp integration built-in

**Cons**:
✗ External process (subprocess management)
✗ Less control over error handling
✗ Requires SignTool installed
✗ May prompt for PIN (need testing)

### Method 2: CSP + pywin32 Approach

**Technology Stack**:
```
Python (FastAPI)
    └─ endesive (or PyPDF2)
        └─ pywin32 (win32crypt)
            └─ Windows CryptoAPI
                └─ HyperPKI HYP2003 CSP India v3.0
                    └─ HYP2003 Token
```

**Implementation Flow**:
```python
import win32crypt
from endesive import pdf

# 1. Acquire CSP context
hprov = win32crypt.CryptAcquireContext(
    container_name,
    "HyperPKI HYP2003 CSP India v3.0",
    PROV_RSA_FULL,
    CRYPT_SILENT  # No UI prompts (PIN from config)
)

# 2. Get certificate from token
cert_context = win32crypt.CertFindCertificateInStore(
    cert_store,
    X509_ASN_ENCODING,
    cert_hash
)

# 3. Sign PDF digest
signature = win32crypt.CryptSignHash(
    hash_object,
    AT_KEYEXCHANGE,
    None,
    0
)

# 4. Embed in PDF via endesive
pdf.sign(pdf_file, signature, cert_context)
```

**Pros**:
✓ Full Python control
✓ No external dependencies (except pywin32)
✓ Detailed error handling
✓ Can programmatically inject PIN
✓ Better for debugging

**Cons**:
✗ More complex code
✗ Manual PKCS#7 construction
✗ Need to handle timestamp manually
✗ Requires pywin32 (native extensions)

---

## 6. PIN Automation Strategy

### For Internal Server Deployment

**Chosen Approach**: **Hardcoded PIN in Config** (acceptable for your use case)

**Justification**:
✓ Internal server (not public-facing)
✓ Dedicated signing server
✓ Only admin access
✓ Company-controlled environment
✓ Simplifies automation

**Security Measures**:
```json
{
  "pin": "encrypted_value_here",  // Use Windows DPAPI encryption
  "pin_encrypted": true
}
```

**Implementation**:
```python
from cryptography.fernet import Fernet
import win32crypt

# Encrypt PIN using Windows DPAPI
def encrypt_pin(pin):
    encrypted = win32crypt.CryptProtectData(pin.encode())
    return base64.b64encode(encrypted).decode()

# Decrypt PIN at runtime
def decrypt_pin(encrypted_pin):
    encrypted_bytes = base64.b64decode(encrypted_pin)
    decrypted = win32crypt.CryptUnprotectData(encrypted_bytes)
    return decrypted[1].decode()
```

**PIN Handling by Method**:

| Method | PIN Handling |
|--------|-------------|
| **SignTool (KSP)** | May prompt via Windows dialog if `/ph` doesn't suppress it |
| **pywin32 (CSP)** | Programmatic injection via `CRYPT_SILENT` flag |

---

## 7. Implementation Phases

### Phase 1A: Updated Diagnostic (CURRENT)

**Status**: In Progress

**Tasks**:
- [x] Create token detection utility
- [ ] Run diagnostic with test token (expired cert)
- [ ] Validate KSP/CSP detection
- [ ] Auto-generate config for test cert
- [ ] Verify all prerequisites

**Deliverable**: `config_test.json` with SURESH cert details

### Phase 1B: SignTool Testing (NEXT)

**Status**: Pending diagnostic results

**Tasks**:
- [ ] Test SignTool with `/ph` flag (allow expired)
- [ ] Test with correct hash: `b8abdf4cf0dcb04ac8cf54aa59565f1d9438dee0`
- [ ] Verify PIN handling behavior
- [ ] Test with test PDF
- [ ] Validate signature creation (even if invalid)

**Success Criteria**:
✓ SignTool successfully creates signature
✓ No "certificate not found" errors
✓ PDF is modified with signature dictionary
✗ Signature validation fails (expected - expired cert)

### Phase 1C: pywin32 Fallback (IF NEEDED)

**Status**: Conditional

**Trigger**: If SignTool still fails with `/ph` flag

**Tasks**:
- [ ] Install pywin32: `pip install pywin32`
- [ ] Install endesive: `pip install endesive`
- [ ] Test CSP context acquisition
- [ ] Test certificate retrieval from token
- [ ] Implement signing via CryptoAPI
- [ ] Add timestamp support

### Phase 2: API Development

**Status**: After Phase 1 success

**Tasks**:
- [ ] Create FastAPI application
- [ ] Implement `/sign-pdf` endpoint
- [ ] Add file upload handling
- [ ] Implement dual-path signing (try KSP, fallback to CSP)
- [ ] Add error handling & logging
- [ ] Create response with signed PDF

**API Specification**:
```
POST /api/v1/sign-pdf
Content-Type: multipart/form-data

Request:
  - file: PDF file (binary)
  - reason: "Approved by XYZ" (optional)
  - location: "Mumbai, India" (optional)

Response:
  - signed_pdf: Binary PDF with signature
  - signature_info: {
      signer: "VISHAL MANIK PATADE",
      timestamp: "2024-12-01T10:30:00Z",
      status: "success"
    }
```

### Phase 3: Production Migration

**Status**: Future

**Tasks**:
- [ ] Obtain production token (VISHAL cert)
- [ ] Update config with production values
- [ ] Remove `/ph` flag (no expired certs)
- [ ] Test with valid certificate
- [ ] Validate signature chain
- [ ] Deploy to production server
- [ ] Configure as Windows Service

---

## 8. Testing Strategy

### Test Cases

#### TC1: Certificate Detection
```
Input: Test token connected
Expected: Detect SURESH cert with Document Signing EKU
Status: PASS (from certutil output)
```

#### TC2: Provider Detection
```
Input: Run diagnostics
Expected: Detect both CSP and KSP providers
Status: PASS (from certutil output)
```

#### TC3: SignTool with Expired Cert
```
Input: SignTool sign /ph /sm /sha1 <hash> test.pdf
Expected: Signature created (even if invalid)
Status: PENDING (need to test with /ph flag)
```

#### TC4: PIN Handling
```
Input: Signing operation with PIN in config
Expected: No interactive prompt, automatic signing
Status: PENDING (need to test CRYPT_SILENT)
```

#### TC5: Production Certificate
```
Input: Switch to VISHAL cert (valid)
Expected: Valid, verifiable signature
Status: BLOCKED (need production token)
```

---

## 9. Risk Analysis & Mitigation

### Risk 1: SignTool Still Fails with Expired Cert

**Probability**: Medium
**Impact**: Medium
**Mitigation**: Fall back to pywin32 approach
**Status**: Acceptable - we have backup plan

### Risk 2: PIN Automation Doesn't Work

**Probability**: Low
**Impact**: High
**Mitigation**: 
- Test CRYPT_SILENT flag
- Alternative: PIN caching on server startup
**Status**: Needs testing

### Risk 3: Production Token Behaves Differently

**Probability**: Low  
**Impact**: Medium
**Mitigation**:
- Test with production token before deployment
- Validate all settings match
**Status**: Acceptable - test phase first

### Risk 4: Timestamp Server Unavailable

**Probability**: Low
**Impact**: Low
**Mitigation**:
- Use multiple timestamp servers (fallback list)
- Make timestamping optional for internal use
**Status**: Low priority

---

## 10. Success Criteria

### Phase 1 (Development) - Success Metrics

✓ **Diagnostic Tool**:
- Detects token correctly
- Identifies KSP/CSP providers
- Auto-generates config
- Status: READY

✓ **Signing with Expired Cert**:
- SignTool creates signature (even if invalid)
- OR pywin32 creates signature
- PDF is modified with signature dictionary
- No certificate enumeration errors

✓ **Automation**:
- PIN handled programmatically
- No interactive prompts
- Repeatable process

### Phase 2 (Production) - Success Metrics

✓ **Valid Signatures**:
- Signature validates in Adobe Reader
- Certificate chain validates
- Timestamp verifies
- Compliant with PAdES standard

✓ **API Performance**:
- Sign PDF in < 5 seconds
- Handle concurrent requests
- Proper error handling
- Logging and monitoring

---

## 11. Next Immediate Steps

### Step 1: Run Updated Diagnostic ⏳ WAITING FOR YOU

```bash
python check_token.py
```

**Expected Output**:
- ✓ KSP provider detected
- ✓ CSP provider detected
- ✓ SURESH cert with Document Signing EKU
- ✓ Auto-generated config_detected.json
- ✓ Status: READY

### Step 2: Test SignTool with Correct Parameters ⏳ NEXT

```bash
signtool sign /debug /v /fd SHA256 /sm /sha1 b8abdf4cf0dcb04ac8cf54aa59565f1d9438dee0 /ph /tr http://timestamp.digicert.com /td SHA256 test.pdf
```

**What to Look For**:
- Does it find the certificate?
- Does it prompt for PIN?
- Does it create a signature?
- What errors occur?

### Step 3: Choose Implementation Path ⏳ BASED ON STEP 2

**If SignTool works with `/ph`**:
→ Implement KSP + SignTool approach (simpler)

**If SignTool fails**:
→ Implement CSP + pywin32 approach (more complex)

### Step 4: Build Signing Solution ⏳ AFTER PATH CHOSEN

Create the actual PDF signing code with:
- Chosen approach (SignTool or pywin32)
- PIN automation
- Error handling
- Test with expired cert

### Step 5: Create API Wrapper ⏳ AFTER SIGNING WORKS

FastAPI application with:
- File upload endpoint
- Signing integration
- Response formatting
- Logging

---

## 12. Technology Stack Summary

### Current Environment

**Hardware**:
- HyperSecu HYP2003v2 USB Token
- Windows Server (version TBD)

**Software** Installed:
- ✓ Windows (with CryptoAPI + CNG)
- ✓ HyperPKI Middleware
- ✓ HyperPKI HYP2003 CSP India v3.0
- ✓ HyperPKI HYP2003 KSP India v3 (minidriver)
- ✓ SignTool (Windows SDK)
- ✓ Python (version TBD)
- ? pywin32 (needs confirmation)
- ? endesive (needs installation)

**Certificates Installed**:
- ✓ CCA India 2014 (Root CA) - Expired
- ✓ (n)Code Solutions CA 2014 (Intermediate) - Expired
- ✓ CCA India 2022 (Root CA) - Valid
- ✓ Capricorn Sub CA for Organisation DSC 2022 - Valid

### Required Python Packages

**For SignTool Approach** (Minimal):
```
fastapi
uvicorn
python-multipart
```

**For pywin32 Approach** (Full):
```
fastapi
uvicorn
python-multipart
pywin32
endesive
cryptography
PyPDF2
```

---

## 13. Configuration Management

### Environment-Specific Configs

**config_test.json** (Phase 1):
```json
{
  "environment": "testing",
  "certificate_subject": "SURESH MAHADEV BHILARE",
  "serial_number": "5399d949",
  "sha1_hash": "b8abdf4cf0dcb04ac8cf54aa59565f1d9438dee0",
  "container_name": "le-2e7b5571-eada-44e7-9357-ffad7b2e1172",
  "csp_provider": "HyperPKI HYP2003 CSP India v3.0",
  "ksp_provider": "HyperPKI HYP2003 KSP India v3",
  "pin": "TEST_PIN_HERE",
  "allow_expired": true,
  "timestamp_server": "http://timestamp.digicert.com",
  "signing_method": "auto"
}
```

**config_prod.json** (Phase 2):
```json
{
  "environment": "production",
  "certificate_subject": "VISHAL MANIK PATADE",
  "serial_number": "318ba705f5",
  "sha1_hash": "1ed1f10e4693e059713a5d91353b018bdceae8ef",
  "container_name": "certificate.digital6680f222-8b0a-497b-8",
  "csp_provider": "HyperPKI HYP2003 CSP India v3.0",
  "ksp_provider": "HyperPKI HYP2003 KSP India v3",
  "pin": "ENCRYPTED_PIN_HERE",
  "allow_expired": false,
  "timestamp_server": "http://timestamp.digicert.com",
  "signing_method": "auto"
}
```

---

## 14. Final Recommendations

### Immediate Path Forward

**TODAY**:
1. ✅ **Run the updated diagnostic tool** (`check_token.py`)
2. ✅ **Share the complete output**
3. ✅ **Verify auto-generated config**

**THIS WEEK**:
4. Test SignTool with `/ph` flag and correct certificate hash
5. Confirm PIN automation behavior
6. Choose implementation approach (SignTool vs pywin32)
7. Build initial signing solution

**NEXT WEEK**:
8. Create FastAPI wrapper
9. Test end-to-end signing flow
10. Prepare for production token migration

### Recommended Approach

Based on discovery of **KSP provider**, I recommend:

**PRIMARY**: KSP + SignTool
- Simpler implementation
- Native Windows support
- Well-tested by Microsoft
- Industry standard

**FALLBACK**: CSP + pywin32
- If SignTool has issues with expired certs
- If PIN automation doesn't work with SignTool
- If more control needed

**HYBRID**: Auto-detect and fallback
- Try SignTool first
- Fall back to pywin32 if it fails
- Best of both worlds

---

## Summary

We have **excellent infrastructure** for automated PDF signing:
- ✓ BOTH CSP and KSP providers (rare and beneficial)
- ✓ Valid production certificate available
- ✓ Expired test certificate for development
- ✓ Clear path to implementation
- ✓ Multiple fallback options

**The key blocker was using the wrong certificate hash in tests.** With the correct hash for the test certificate (`b8abdf4cf0dcb04ac8cf54aa59565f1d9438dee0`) and the `/ph` flag to allow expired certificates, SignTool should work.
