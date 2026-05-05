# SETUP — PDF Digital Signing API

End-to-end setup for the digital signing service on a Windows host. The service signs PDFs using a **HyperSecu HYP2003 USB token** through the Windows CryptoAPI (CSP), so a physically-present USB token and the HyperPKI middleware are non-negotiable prerequisites.

---

## 1. System Prerequisites

| Component | Required Version / State |
|-----------|--------------------------|
| OS | Windows 10 / 11 / Server (64-bit) |
| Python | 3.9 or higher (64-bit) |
| USB Token | **HyperSecu HYP2003v2** with a Document-Signing certificate |
| HyperPKI Middleware | Installed (provides the CSP/KSP providers) |
| Network | Optional — only needed if RFC-3161 timestamping is enabled |

---

## 2. Install the HyperPKI Middleware

The middleware is what registers the **HyperPKI HYP2003 CSP India v3.0** provider with the Windows CryptoAPI. Without it, `CryptAcquireContext` fails and the service refuses to start.

1. Plug the USB token into the host.
2. Install the HyperPKI middleware package shipped by HyperSecu (the installer is provided by the certificate vendor / token supplier).
3. Reboot if the installer asks for it.
4. Verify the providers are visible:

   ```powershell
   certutil -csplist | Select-String "HyperPKI"
   ```

   Expected lines:

   ```
   Provider Name: HyperPKI HYP2003 CSP India v3.0
   Provider Name: HyperPKI HYP2003 KSP India v3
   ```

If neither line is present, the middleware was not installed correctly — the service cannot sign until this is fixed.

---

## 3. Verify the Certificate is Visible to Windows

The signer uses the **Windows Certificate Store (`Cert:\CurrentUser\My`)** — not the token directly. The token's certificates must be propagated into that store, which the middleware does automatically when the token is plugged in and a user logs in.

```powershell
certutil -store -user My
```

Look for the certificate that will sign — the relevant fields are:
- `Subject:` — must match the `certificate.subject` in `config.json`.
- `Cert Hash(sha1):` — must match `certificate.sha1_hash`.
- `Key Container =` — must match `certificate.container_name`.
- `Provider =` — must match `providers.csp_name`.
- `Enhanced Key Usage` — must include `1.3.6.1.4.1.311.10.3.12` (Document Signing) **or** `1.2.840.113583.1.1.5` (Adobe PDF Signing).

If the certificate is missing, leave the token plugged in for ~30 s and re-run the command — Windows propagates certs from the token on a delay.

---

## 4. Generate `config.json` from the Live Token

A helper script does the introspection and emits a starter config:

```powershell
python detect_certificate.py
```

What it does:
1. Lists detected HyperPKI providers.
2. Enumerates `Cert:\CurrentUser\My`.
3. Picks the first certificate that has a Document Signing EKU.
4. Writes `config_detected.json` with subject / serial / SHA1 hash / container / provider filled in.

Open `config_detected.json`, set the two placeholders:

```jsonc
{
  ...
  "pin": "CHANGE_ME",          // The PIN you use to log into the token
  "api_key": "CHANGE_ME"        // The Bearer token clients will send
}
```

Then back up the existing `config.json` and rename `config_detected.json` → `config.json`.

---

## 5. Project Installation

```powershell
git clone https://github.com/IT-Ops-1706/pdf_digital_sign.git
cd pdf_digital_sign

python -m venv venv
.\venv\Scripts\Activate.ps1

pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks venv activation:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Critical packages and their roles:

| Package | Role |
|---------|------|
| `pywin32` | Windows CryptoAPI bindings (loaded via `ctypes` in `sign_pdf.py`) |
| `endesive` | Builds the PKCS#7 / PAdES signature blob and embeds it in the PDF |
| `cryptography` | Parses the X.509 certificate, exposes subject DN |
| `PyPDF2` | Validates and (where needed) repairs the input PDF before signing |
| `Pillow` | Required transitively by endesive for signature-appearance rendering |
| `fastapi`, `uvicorn`, `python-multipart` | The HTTP layer |
| `pydantic` | Request/response models in `models.py` |
| `python-dotenv` | Imported by `config_manager.py` (env-file loading scaffold) |

---

## 6. Configuration Reference (`config.json`)

```jsonc
{
  "environment": "production",
  "certificate": {
    "subject":         "ASHOK DEVKAJI GUNJAL",                  // Friendly name (logging only)
    "serial_number":   "5498eaeb3ceef45c",                        // Cert serial (informational)
    "sha1_hash":       "8ea3b336a572a35d47595c3b5bddd518283a4aed", // CRITICAL — used to find the cert
    "container_name":  "CA692DA0-E41A-484A-880C-2414A4162CBE",   // CRITICAL — CSP key container
    "email":           ""                                          // Embedded as 'contact' in the signature
  },
  "providers": {
    "csp_name": "HyperPKI HYP2003 CSP India v3.0",                // Must match certutil -csplist
    "csp_type": 1                                                  // PROV_RSA_FULL
  },
  "signing": {
    "digest_algorithm": "sha256",
    "signature_position": {
      "page": 1,         // 1-indexed; -1 means last page
      "x": 375, "y": 55,
      "width": 180, "height": 80
    },
    "signature_reason":    "Approved Digital Signature",
    "signature_location":  "Pune, Maharashtra, India",
    "signature_appearance": { "font_size": 4 }
  },
  "timestamp": {
    "enabled": false,                                              // Set true to RFC-3161 timestamp
    "url":     "http://timestamp.digicert.com"
  },
  "pin":     "12345678",                                           // Token PIN (auto-injected via PP_KEYEXCHANGE_PIN)
  "api_key": "BabajiShivram@1706"                                 // Bearer token for API auth
}
```

`pin` and `api_key` are secrets — keep them out of public diffs. Rotate the API key before going live.

---

## 7. Run the Service

```powershell
python api_server.py
```

You should see:

```
╔══════════════════════════════════════════════════════════════════╗
║                  PDF DIGITAL SIGNING API SERVER                   ║
╚══════════════════════════════════════════════════════════════════╝
...
INFO:     Uvicorn running on http://127.0.0.1:8005
```

Default bind: `127.0.0.1:8005`. To expose on the LAN, edit the `uvicorn.run(...)` call in `api_server.py` and change `host` to `0.0.0.0`.

Swagger UI: `http://127.0.0.1:8005/docs`.

---

## 8. Smoke Test

```powershell
$h = @{ Authorization = "Bearer BabajiShivram@1706" }

# Health (no auth needed) — also confirms the cert was found at startup
Invoke-RestMethod -Uri "http://127.0.0.1:8005/health"

# Get current signing config
Invoke-RestMethod -Uri "http://127.0.0.1:8005/config" -Headers $h

# Sign a PDF — the response is the signed PDF binary
Invoke-WebRequest -Uri "http://127.0.0.1:8005/sign" `
                  -Method Post -Headers $h `
                  -Form @{ file = Get-Item "C:\samples\test.pdf" } `
                  -OutFile "C:\samples\test_signed.pdf"
```

Open the resulting PDF in Adobe Reader and confirm the signature panel shows the signer name + timestamp.

---

## 9. Update Signing Configuration at Runtime

`PUT /config/signing` lets ops change the visual signature placement / reason / location / font size **without restarting** the service:

```powershell
$body = @{
  signature_position    = @{ page = 1; x = 400; y = 60; width = 180; height = 80 }
  signature_reason      = "Approved Digital Signature"
  signature_location    = "Pune, Maharashtra, India"
  signature_appearance  = @{ font_size = 6 }
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://127.0.0.1:8005/config/signing" `
                  -Method Put -Headers $h `
                  -ContentType "application/json" -Body $body
```

Updates are persisted to `config.json` immediately and take effect on the next signing request.

---

## 10. First-Run Checklist

- [ ] `certutil -csplist` shows the HyperPKI CSP & KSP providers.
- [ ] `certutil -store -user My` shows the target signing certificate with a Document-Signing EKU.
- [ ] `config.json` `sha1_hash` and `container_name` match the values from step 3.
- [ ] `config.json` has the correct `pin` (token PIN) and `api_key` (rotated from default).
- [ ] `python api_server.py` starts and logs `PDF signer initialized successfully`.
- [ ] `GET /health` returns `200` with the certificate's `valid_until` date.
- [ ] A test PDF posted to `/sign` returns a signed PDF that Adobe Reader validates.
