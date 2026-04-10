"""
Certificate Detection Utility
Scans the Windows certificate store and USB token for signing certificates.
Outputs a ready-to-use config.json snippet.
"""

import subprocess
import re
import json
import sys


def run_certutil(*args):
    """Run certutil command and return output"""
    cmd = ["certutil"] + list(args)
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=30, encoding="utf-8", errors="replace"
        )
        return result.stdout + result.stderr
    except Exception as e:
        return f"ERROR: {e}"


def parse_certificates(output):
    """Parse certutil output into certificate list"""
    certs = []
    # Split by certificate separator
    blocks = re.split(r"={4,}", output)

    for block in blocks:
        cert = {}

        # Subject
        match = re.search(r"Subject:\s*(.+)", block)
        if match:
            cert["subject_raw"] = match.group(1).strip()
            cn_match = re.search(r"CN=([^,\r\n]+)", cert["subject_raw"])
            cert["subject"] = cn_match.group(1).strip() if cn_match else cert["subject_raw"]

        # Serial Number
        match = re.search(r"Serial Number:\s*([0-9a-fA-F\s]+)", block)
        if match:
            cert["serial_number"] = match.group(1).strip().replace(" ", "")

        # SHA1 Hash (Cert Hash)
        match = re.search(r"Cert Hash\(sha1\):\s*([0-9a-fA-F\s]+)", block)
        if match:
            cert["sha1_hash"] = match.group(1).strip().replace(" ", "")

        # Container Name
        match = re.search(r"Key Container\s*=\s*(.+)", block)
        if not match:
            match = re.search(r"KeyContainerName\s*=\s*(.+)", block)
        if match:
            cert["container_name"] = match.group(1).strip()

        # Provider Name
        match = re.search(r"Provider\s*=\s*(.+)", block)
        if match:
            cert["provider"] = match.group(1).strip()

        # Not Before / Not After
        match = re.search(r"NotBefore:\s*(.+)", block)
        if match:
            cert["valid_from"] = match.group(1).strip()
        match = re.search(r"NotAfter:\s*(.+)", block)
        if match:
            cert["valid_until"] = match.group(1).strip()

        # EKU (Enhanced Key Usage)
        eku_match = re.findall(r"(\d+\.\d+\.\d+[\d.]+)", block)
        cert["ekus"] = eku_match if eku_match else []

        # Check for Document Signing EKU
        doc_signing_oids = [
            "1.3.6.1.4.1.311.10.3.12",  # Microsoft Document Signing
            "1.2.840.113583.1.1.5",       # Adobe PDF Signing
        ]
        cert["has_document_signing"] = any(oid in cert["ekus"] for oid in doc_signing_oids)

        # Only add if we found meaningful data
        if "sha1_hash" in cert and "subject" in cert:
            certs.append(cert)

    return certs


def detect_csp_providers():
    """Detect available CSP providers"""
    output = run_certutil("-csplist")
    providers = []

    for match in re.finditer(r"Provider Name:\s*(.+)", output):
        name = match.group(1).strip()
        if "hyperpki" in name.lower() or "hyp2003" in name.lower():
            providers.append(name)

    return providers


def main():
    print("=" * 70)
    print("  CERTIFICATE DETECTION UTILITY")
    print("  Scanning Windows Certificate Store & USB Token...")
    print("=" * 70)

    # Step 1: Detect CSP providers
    print("\n[1] Detecting CSP Providers...")
    providers = detect_csp_providers()
    if providers:
        for p in providers:
            print(f"    FOUND: {p}")
    else:
        print("    No HyperPKI CSP providers found")
        print("    (Will use whatever provider is linked to the certificate)")

    # Step 2: Scan certificate store
    print("\n[2] Scanning Certificate Store (Current User\\My)...")
    output = run_certutil("-store", "-user", "My")

    certs = parse_certificates(output)
    print(f"    Found {len(certs)} certificate(s)")

    if not certs:
        print("\n    No certificates found in store!")
        print("    Make sure the USB token is plugged in.")
        print("\n    Raw certutil output:")
        print(output[:2000])
        sys.exit(1)

    # Step 3: Display all certificates
    print("\n[3] Certificate Details:")
    print("-" * 70)

    signing_certs = []

    for i, cert in enumerate(certs):
        print(f"\n  Certificate #{i + 1}:")
        print(f"    Subject:        {cert.get('subject', 'N/A')}")
        print(f"    Serial Number:  {cert.get('serial_number', 'N/A')}")
        print(f"    SHA1 Hash:      {cert.get('sha1_hash', 'N/A')}")
        print(f"    Container:      {cert.get('container_name', 'N/A')}")
        print(f"    Provider:       {cert.get('provider', 'N/A')}")
        print(f"    Valid From:     {cert.get('valid_from', 'N/A')}")
        print(f"    Valid Until:    {cert.get('valid_until', 'N/A')}")
        print(f"    Document Sign:  {'YES' if cert.get('has_document_signing') else 'NO'}")

        if cert.get("has_document_signing"):
            signing_certs.append(cert)
            print(f"    >>> SUITABLE FOR PDF SIGNING <<<")

    # Step 4: Generate config
    print("\n" + "=" * 70)

    if signing_certs:
        # Use the first document signing cert
        chosen = signing_certs[0]
        if len(signing_certs) > 1:
            print(f"\n  Found {len(signing_certs)} signing certificates. Using the first one.")
            print(f"  If you want a different one, update config.json manually.\n")
    else:
        # Fallback: use the first cert found
        print("\n  WARNING: No certificate with Document Signing EKU found!")
        print("  Using the first certificate found (may not work for PDF signing).\n")
        chosen = certs[0]

    csp_name = chosen.get("provider", "")
    if not csp_name and providers:
        csp_name = providers[0]

    config = {
        "environment": "production",
        "certificate": {
            "subject": chosen.get("subject", ""),
            "serial_number": chosen.get("serial_number", ""),
            "sha1_hash": chosen.get("sha1_hash", ""),
            "container_name": chosen.get("container_name", ""),
            "email": ""
        },
        "providers": {
            "csp_name": csp_name,
            "csp_type": 1
        },
        "signing": {
            "digest_algorithm": "sha256",
            "signature_position": {
                "page": 1,
                "location": "bottom-right",
                "x": 375,
                "y": 55,
                "width": 180,
                "height": 80
            },
            "signature_reason": "Approved Digital Signature",
            "signature_location": "Pune, Maharashtra, India",
            "signature_appearance": {
                "show_date": True,
                "show_reason": True,
                "show_location": True,
                "font_size": 4,
                "validation_status": "verified"
            }
        },
        "timestamp": {
            "enabled": False,
            "url": "http://timestamp.digicert.com",
            "comment": "Enable timestamping for long-term validity (requires internet)"
        },
        "pin": "CHANGE_ME",
        "api_key": "CHANGE_ME"
    }

    print("\n  GENERATED CONFIG (config_detected.json):")
    print("-" * 70)
    config_json = json.dumps(config, indent=2)
    print(config_json)

    # Save to file
    output_path = "config_detected.json"
    with open(output_path, "w") as f:
        f.write(config_json)

    print(f"\n  Saved to: {output_path}")
    print(f"\n  NEXT STEPS:")
    print(f"  1. Open {output_path} and set your 'pin' and 'api_key'")
    print(f"  2. Rename it to config.json (backup the old one first)")
    print(f"  3. Run: python api_server.py")
    print("=" * 70)


if __name__ == "__main__":
    main()
