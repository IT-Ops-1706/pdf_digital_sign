# HANDOVER — PDF Digital Signing API

A condensed brief for the next engineer / operator taking over the service. If you read only one document in this repo, read this one.

---

## TL;DR

- FastAPI service that accepts a PDF, signs it through a **HyperSecu HYP2003 USB token** via Windows CryptoAPI, and returns the signed PDF.
- Single-token, single-lock serialization (USB token cannot service concurrent CSP sessions).
- Bearer-token auth, hourly JSON request logs, on-the-fly signing-config updates.
- Lives at `127.0.0.1:8005`, repo `https://github.com/IT-Ops-1706/pdf_digital_sign.git`.
- Runs only on Windows, only when the HyperPKI middleware and the USB token are present.

For deep dives, see:
- `SETUP.md` — install, middleware, certificate, configuration.
- `BUSINESS_LOGIC.md` — pipeline phases, CryptoAPI flow, API contract.
- `Readme.md` — original long-form design notes.

---

## 1. Configuration That Operators Must Know

These are the live, operator-facing configuration knobs in `config.json`:

| Field | Current Value | Purpose |
|-------|---------------|---------|
| `certificate.sha1_hash` | `8ea3b336a572a35d47595c3b5bddd518283a4aed` | Used to look up the cert in `Cert:\CurrentUser\My`. **Change this whenever the production certificate is rotated.** |
| `certificate.container_name` | `CA692DA0-E41A-484A-880C-2414A4162CBE` | CSP key container — comes from the cert's key-prov info. Must change with the cert. |
| `certificate.subject` | `ASHOK DEVKAJI GUNJAL` | Friendly name; surfaces in `/health`. |
| `providers.csp_name` | `HyperPKI HYP2003 CSP India v3.0` | The exact CSP provider name from `certutil -csplist`. |
| `pin` | `12345678` | Token PIN; injected programmatically. **Must match the token's actual PIN** or every signing call fails. |
| `api_key` | `BabajiShivram@1706` | Bearer token clients send. **Rotate before going to production.** |
| `signing.signature_position.page` | `1` | 1-indexed; `-1` = last page. |
| `signing.signature_position.{x,y,width,height}` | `375, 55, 180, 80` | Signature widget position on the chosen page (PDF points). |
| `signing.signature_reason` | `Approved Digital Signature` | Written into PKCS#7 metadata. |
| `signing.signature_location` | `Pune, Maharashtra, India` | Written into PKCS#7 metadata. |
| `signing.signature_appearance.font_size` | `4` | Font size of the visible widget text. |
| `timestamp.enabled` | `false` | Toggle to `true` and set `timestamp.url` to enable RFC-3161 timestamping (requires outbound HTTPS). |

Any of the `signing.*` fields can be changed at runtime via `PUT /config/signing` — no restart needed.
The `certificate.*`, `providers.*`, `pin`, and `api_key` fields require a service restart.

---

## 2. What's Where

```
pdf_digital_sign/
├── api_server.py         FastAPI app + lifespan (cert lookup at startup)
├── routes.py             Endpoints: /, /health, /sign, /config, /config/signing
├── auth.py               Bearer-token validation (api_key from config)
├── sign_pdf.py           Core: CryptoAPI bindings, USBTokenKey, PDFSigner
├── config_manager.py     load/save/sanitize config.json, partial-update logic
├── models.py             Pydantic request/response models
├── logger.py             Hourly JSON request logger
├── detect_certificate.py CLI helper to introspect token & emit a starter config
├── config.json           Live runtime configuration
├── requirements.txt
├── Readme.md             Long-form design history
├── SETUP.md              Full install + token middleware + first-run checklist
├── BUSINESS_LOGIC.md     Per-phase signing pipeline & API contract
└── HANDOVER.md           You are here
```

Runtime-only directories (gitignored, created on demand): `logs/`, `venv/`, `__pycache__/`.

---

## 3. Day-to-Day Operations

### Start the service
```powershell
.\venv\Scripts\Activate.ps1
python api_server.py
```
Bind: `127.0.0.1:8005`. Edit the `uvicorn.run(...)` call in `api_server.py` to expose on the LAN.

### Auth
Header: `Authorization: Bearer BabajiShivram@1706` (rotate before going to prod).

### Sign a PDF
```powershell
$h = @{ Authorization = "Bearer BabajiShivram@1706" }
Invoke-WebRequest -Uri "http://127.0.0.1:8005/sign" `
                  -Method Post -Headers $h `
                  -Form @{ file = Get-Item "C:\samples\test.pdf" } `
                  -OutFile "C:\samples\test_signed.pdf"
```

### Check service health
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8005/health"
```

### Read / update signing config at runtime
```powershell
# Read
Invoke-RestMethod -Uri "http://127.0.0.1:8005/config" -Headers $h

# Update only the fields you need
$body = @{ signature_position = @{ page = 1 } } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8005/config/signing" `
                  -Method Put -Headers $h `
                  -ContentType "application/json" -Body $body
```

### Regenerate config from a fresh / rotated token
```powershell
python detect_certificate.py
# Edit config_detected.json: set 'pin' and 'api_key'
# Back up config.json, then rename config_detected.json -> config.json
# Restart the service
```

---

## 4. Where the Logs Are

```
logs/<YYYY-MM-DD>_<HH>.log
```

One file per hour, JSON-lines format. Three event types:
- `request_start` — when a `/sign` call begins (filename, size).
- `request_complete` — when it ends (success bool, processing seconds, error if any).
- `config_update` — when `PUT /config/signing` is called (changes dict).

Each `request_start` and `request_complete` share the same `request_id`, which is `<filename>_<HHMMSS_microseconds>` — use it to correlate.

The log file the application server prints to stdout uses the standard Python logging format and is **not** persisted to disk by default; redirect stdout if you need it.

---

## 5. Common Failures & Fixes

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| Service refuses to start: `Certificate not found with hash …` | `sha1_hash` in config doesn't match any cert in `Cert:\CurrentUser\My` | Run `detect_certificate.py`; copy the discovered hash into `config.json`. Confirm token is plugged in. |
| Service starts, every `/sign` returns 500 with `Failed to acquire CSP context. Error: -2146893809` | The `csp_name` or `container_name` in config doesn't match the cert's key-prov info | Re-run `detect_certificate.py` to get the correct values. |
| Signing prompts the user for a PIN dialog | The PIN injection (`PP_KEYEXCHANGE_PIN` / `PP_SIGNATURE_PIN`) failed | Check the PIN in `config.json` is correct; some HyperPKI versions require the token to be unlocked once interactively after a reboot before silent PIN works. |
| Signing fails with `SCARD_W_WRONG_CHV` | Wrong PIN | Update `config.pin` to the actual token PIN. **Do NOT keep retrying** — a few wrong attempts will lock the token. |
| Token works once, fails on the second concurrent request | Concurrency bypass | Confirm only one `api_server.py` process is running. The `asyncio.Lock` only protects within a single process. |
| `/health` returns degraded, `valid_until` is in the past | Certificate has expired | Get a renewed cert provisioned to the token, run `detect_certificate.py`, update `config.json`, restart. |
| All requests return 401 | Bearer token mismatch | Confirm clients send `Authorization: Bearer <api_key>` and that `<api_key>` matches `config.api_key`. |
| Timestamp embedding fails | TSA URL unreachable, or proxy blocks outbound HTTP | Either set `timestamp.enabled = false`, or fix outbound network access to `timestamp.digicert.com` (port 80). |
| PDF signed but Adobe Reader shows "signature is invalid" | The certificate chain isn't trusted by Adobe (production cert from a non-AATL CA, or expired chain) | This is an Adobe trust-store issue, not a service issue — install the issuing CA into Adobe's trust list, or use a cert from an AATL-listed CA. |

---

## 6. Things You Should NOT Do

- **Do not** run two instances of `api_server.py` against the same token. The `asyncio.Lock` is per-process; two processes will collide on the token and produce CSP errors.
- **Do not** unplug the USB token while the service is running. The CryptoAPI cert context is cached in memory at startup; pulling the token does not invalidate it, so the service will appear "alive" but every `/sign` call will fail with hardware errors.
- **Do not** raise the 50 MB upload cap without confirming the token can sign the resulting hash within the request timeout — extremely large PDFs are almost always client bugs.
- **Do not** edit `config.json` by hand while the service is running and the runtime is mid-write of a `PUT /config/signing` — use the API endpoint instead, which writes atomically.
- **Do not** log `config.pin` or `config.api_key`. The codebase deliberately avoids logging both; keep it that way.
- **Do not** commit a `config.json` containing the production PIN to git. The current value is committed for internal-server convenience; treat it as a development credential and rotate before going public.

---

## 7. Repo & Branching

- Remote: `origin = https://github.com/IT-Ops-1706/pdf_digital_sign.git`
- Default branch: `main` — direct commits land here today; introduce PR review before opening up access.
- `.gitignore` excludes `.env`, `logs/`, `__pycache__/`, `*.pyc`. Don't add them.

---

## 8. Contact / Ownership

This service was built for an internal Babaji Shivram automation pipeline. Code under: `Backend/Python Projects/pdf_merge_utility/pdf_digital_sign/`. When in doubt, check the per-hour log file for the failing request — `request_start` and `request_complete` events together capture the full lifetime of any request.
