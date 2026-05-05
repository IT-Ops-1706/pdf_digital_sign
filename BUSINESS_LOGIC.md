# BUSINESS LOGIC — PDF Digital Signing API

How the service works, end to end. Read alongside `sign_pdf.py` for line-level reference; this document captures **what** happens and **why** independently of the implementation.

---

## 1. Purpose

Provide an HTTP service that returns a **PAdES-compatible digitally-signed PDF** for any PDF that is uploaded to it, using a **HyperSecu HYP2003 USB token** as the signing key holder. The signing key never leaves the token; the service only orchestrates Windows CryptoAPI calls that ask the token to sign a SHA-256 hash.

The same workflow could in principle be performed manually in Adobe Acrobat — this service exists to make that an unattended, queue-able, audit-logged HTTP call.

---

## 2. High-Level Flow

```
            ┌────────────────────┐
 client ──▶ │ POST /sign         │  Bearer-protected, multipart/form-data
            └────────┬───────────┘
                     │ asyncio.Lock guarantees one signing job at a time
                     ▼
            ┌────────────────────────────┐
            │ Validate & repair PDF      │  PyPDF2 — handles trailing junk
            └────────┬───────────────────┘
                     ▼
            ┌────────────────────────────┐
            │ CryptoAPI: acquire context │  CryptAcquireContextW(CRYPT_SILENT)
            │ Inject PIN                 │  CryptSetProvParam(PP_KEYEXCHANGE_PIN)
            │ Hash data, sign hash       │  CryptCreateHash + CryptHashData + CryptSignHashW
            └────────┬───────────────────┘
                     ▼
            ┌────────────────────────────┐
            │ endesive embeds PKCS#7     │  Adds /Sig dictionary, /ByteRange,
            │ blob into PDF              │  signature appearance widget on chosen page
            └────────┬───────────────────┘
                     ▼
            ┌────────────────────────────┐
 client ◀── │ StreamingResponse          │  Original PDF + signature increment
            │ Content-Disposition:       │  filename = <name>_signed.pdf
            │   attachment;              │
            └────────────────────────────┘
```

---

## 3. Startup Lifecycle

`api_server.py` uses FastAPI's `lifespan` context manager to handle one-time work:

1. **Construct** `PDFSigner(config_path="config.json")` — loads & validates config.
2. **Open** the Windows certificate store at `Cert:\CurrentUser\My`.
3. **Find** the certificate by `sha1_hash` (config field). Failure here aborts startup with a hard 500 — the service will not start without a usable cert.
4. **Cache** the certificate context (`p_cert_ctx`), the DER-encoded cert bytes, and the `cryptography.x509.Certificate` object on the `signer` instance.
5. **Wire** the global `signer` and `sign_lock` references into `routes.py` and `auth.py`.
6. **On shutdown**: free the cert context and close the store (`CertFreeCertificateContext`, `CertCloseStore`).

Caching the cert at startup means subsequent `/sign` requests skip the store-open / find-cert overhead — ~hundreds of ms saved per request.

---

## 4. The Signing Pipeline (per `/sign` request)

### Step 1 — Auth & validation
- `Authorization: Bearer <api_key>` is checked against `config.api_key` (`auth.py`).
- File extension must end in `.pdf`; size must be > 0 and ≤ 50 MB; otherwise `400` / `413`.
- A request ID is generated: `<filename>_<HHMMSS_microseconds>` — used as the correlation key in logs.

### Step 2 — Acquire the signing lock
`async with sign_lock:` — `asyncio.Lock` ensures **only one signing call at a time**. The USB token cannot service concurrent CryptoAPI sessions; without this lock, the second request fails with a CSP error (`NTE_BAD_KEY_STATE` or similar). Additional requests wait in FIFO order — clients see longer latency, never an error.

### Step 3 — Validate & repair the PDF
`validate_and_repair_pdf` (in `sign_pdf.py`):

- Confirms the buffer starts with `%PDF-`.
- Opens the PDF with PyPDF2 to count pages.
- Locates the last `%%EOF` marker. If there are bytes **after** it (a common artefact of PDFs that have been concatenated or improperly post-processed), trims everything past the marker and appends a `\n`.
- Returns the (possibly repaired) buffer plus the page count.

This repair is necessary because endesive refuses to sign PDFs with trailing junk — and several upstream document generators emit them.

### Step 4 — Determine the target page
- `config.signing.signature_position.page` is **1-indexed**.
- Special value `-1` → last page (set by the API when a client passes `page: 0` in `PUT /config/signing`).
- Out-of-range pages are clamped: page `> num_pages` becomes the last page, page `< 1` becomes the first.

### Step 5 — Acquire the CSP context & inject the PIN
This is the only "sensitive" sequence — happens inside `USBTokenKey.sign()`:

1. `CryptAcquireContextW(container_name, csp_provider, PROV_RSA_FULL, CRYPT_SILENT)` — `CRYPT_SILENT` suppresses any UI prompts. If it fails (some CSP versions don't honor it), retry without the flag.
2. `CryptSetProvParam(hprov, PP_KEYEXCHANGE_PIN, pin_bytes, 0)` — push the PIN into the CSP. If that fails, fall back to `PP_SIGNATURE_PIN`. If both fail, log a warning — the token may then prompt interactively, which **breaks unattended operation** (this is the failure mode to watch for in production).

The PIN is read once from `config.pin` and held only inside the function scope — it is never logged.

### Step 6 — Hash and sign
1. `CryptCreateHash(CALG_SHA_256)`.
2. `CryptHashData(data_buffer)`.
3. `CryptSignHashW(AT_KEYEXCHANGE)` twice: first to query the signature size, then to actually sign into a buffer of that size.
4. **Reverse the byte order** of the resulting signature — Windows returns RSA signatures in little-endian; PKCS#7 / PAdES expects big-endian. This is `bytes(raw_sig[::-1])` in the code.
5. `CryptDestroyHash` and `CryptReleaseContext` are always called (in a `finally`).

### Step 7 — Embed via endesive
`endesive.pdf.cms.sign(pdf_data, dct, usb_key, cert_object, [], "sha256", None, tsa_url)` does:

- Constructs the PKCS#7 SignedData structure with the cert and the signature from Step 6.
- Reserves space in the PDF (`aligned: 8192` bytes) for the signature block.
- Writes the `/Sig` field, `/ByteRange`, and the visible widget (text in the rectangle defined by `signaturebox`).
- If `tsa_url` is set, contacts the timestamp authority and embeds the RFC-3161 timestamp inside the SignedData.

The function returns the **signature increment** — the bytes appended after the original PDF, not the full output. The signer concatenates: `signed = pdf_data + signature_increment` and returns it.

### Step 8 — Response
`StreamingResponse` with `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="<name>_signed.pdf"`, and a few diagnostic `X-*` headers (original/signed sizes, original/signed filenames).

---

## 5. The Signature Appearance

The visible widget on the page contains three lines, hard-coded in `sign_pdf.py`:

```
Digitally signed by <Common Name from cert>
DN: <full RFC-4514 distinguished name from cert>
Date: 2025.12.01 11:16:00 +05'30'
```

Position, dimensions, and font size are entirely config-driven (`signature_position` + `signature_appearance.font_size`). The signer does not render a graphic / handwritten image — the widget is text only.

`signature_reason` and `signature_location` are written into the **PKCS#7 metadata** (`/Reason`, `/Location` on the `/Sig` dictionary) but do **not** appear in the visible widget; Adobe Reader shows them in the signature properties panel.

---

## 6. Concurrency Model

- **One worker, one lock.** A single `asyncio.Lock` (`sign_lock`) gates all access to the USB token. Bypassing it will produce non-deterministic CSP failures.
- **No queue depth limit.** Unlike the printing service, there is no `MAX_QUEUE_SIZE`. FastAPI / Uvicorn will accept connections up to the OS / worker limit and they wait at the lock. Long queues are visible only as elevated p99 latency.
- **Per-request duration.** Hash + sign on the token is the wall-clock dominant — typically 1–3 s per PDF, plus < 100 ms for endesive to assemble the increment.

---

## 7. Storage Model

```
logs/
  2025-12-09_16.log    ← all events from 16:00 - 16:59 of that date
  2025-12-09_17.log
  ...
config.json            ← live config (mutated by PUT /config/signing)
```

There is **no persistent storage of the signed PDFs themselves**. Output is streamed back to the client and forgotten. If a downstream system needs an archive, the client is responsible for storing the signed bytes.

Logs are JSON-lines, one event per line. Three event types:

| `type`             | Fields |
|--------------------|--------|
| `request_start`    | `request_id`, `filename`, `file_size`, `status: processing` |
| `request_complete` | `request_id`, `filename`, `success`, `processing_time_seconds`, `status`, optional `error` |
| `config_update`    | `success`, `status`, `changes` |

---

## 8. API Contract

### `POST /sign` — Bearer-protected
- **Body**: `multipart/form-data` with a single `file` field (the PDF).
- **Success**: `200` with `application/pdf` body — the signed PDF.
- **Headers on success**: `Content-Disposition`, `Content-Length`, `X-Original-Filename`, `X-Signed-Filename`, `X-Original-Size`, `X-Signed-Size`.
- **Errors**: `400` (not a PDF / empty), `401` (auth), `413` (> 50 MB), `500` (signing failure), `503` (signer not initialized).

### `GET /health` — public
Returns `{ status: "healthy" | "degraded", certificate: { subject, valid_until }, timestamp }`. `503` if the cert wasn't loaded at startup.

### `GET /config` — Bearer-protected
Returns a sanitized view of `config.json` — certificate subject + email, signing settings, timestamp.enabled. Crucially, the `pin`, `api_key`, `sha1_hash`, `container_name`, and `provider` are **omitted**.

### `PUT /config/signing` — Bearer-protected
Accepts a `SigningConfigUpdate` (Pydantic model in `models.py`). Only the fields supplied are applied. Persists to `config.json` and logs a `config_update` event.

### `GET /` — public
Returns service metadata + endpoint listing.

---

## 9. Why the Architecture Looks This Way

| Decision | Reason |
|----------|--------|
| Cert lookup at startup, cached on instance | Avoids repeating an expensive store enumeration on every request. |
| `CRYPT_SILENT` + programmatic PIN | Required for unattended server operation; avoids the Windows credential UI. |
| Reverse signature byte order | Windows CryptoAPI returns little-endian RSA signatures; PKCS#7 spec is big-endian. |
| `asyncio.Lock`, not `multiprocessing` | The token cannot be shared across processes; lock-based serialization is the only safe pattern. |
| 50 MB upload cap | Sanity bound — the token's signing time is independent of PDF size, so unusually large files almost always indicate a client bug. |
| Validate-and-repair PDF before signing | endesive is strict about trailing-byte integrity; many real-world generators emit junk. |
| `aligned: 8192` in the dct | Reserves enough space for the signature blob + timestamp; smaller values cause endesive to fail on production-CA certs. |
| Sanitized `/config` endpoint | Lets ops verify config without ever exposing PIN / API key over the wire. |

---

## 10. Operational Invariants

These must hold for the service to function:

1. The HyperSecu HYP2003 USB token is plugged in and unlocked.
2. The HyperPKI middleware is installed and the CSP provider name in `config.json` matches `certutil -csplist`.
3. The certificate identified by `sha1_hash` is present in `Cert:\CurrentUser\My` (re-propagated by middleware on each token plug-in).
4. The certificate has a Document-Signing EKU and is not revoked.
5. `config.pin` matches the token's actual PIN (otherwise CSP returns `SCARD_W_WRONG_CHV` and the request fails).
6. Only one `api_server.py` process is running per token (multiple processes will collide on the lock and on the token itself).
