"""
PDF Signing Utility - AUTOMATIC PIN VERSION
Automatically uses PIN from config.json without prompts
"""

import os
import sys
import io
import json
import ctypes
from ctypes import wintypes
from datetime import datetime

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

try:
    from endesive.pdf import cms
    from cryptography import x509
    from cryptography.hazmat.backends import default_backend
    from PyPDF2 import PdfReader
except ImportError as e:
    print(f"\n[ERROR] Missing required library: {e}")
    print("\nPlease install: pip install endesive cryptography pywin32 PyPDF2")
    sys.exit(1)

# Windows CryptoAPI Constants
PROV_RSA_FULL = 1
AT_KEYEXCHANGE = 1
CALG_SHA_256 = 0x0000800c
CERT_STORE_PROV_SYSTEM = 10
CERT_SYSTEM_STORE_CURRENT_USER = 0x00010000
X509_ASN_ENCODING = 0x00000001
PKCS_7_ASN_ENCODING = 0x00010000
CERT_FIND_HASH = 0x10000
CERT_KEY_PROV_INFO_PROP_ID = 2
PP_SIGNATURE_PIN = 33  # For setting signature PIN
PP_KEYEXCHANGE_PIN = 32  # For setting key exchange PIN
CRYPT_SILENT = 0x40

# Load Windows DLLs
crypt32 = ctypes.windll.crypt32
advapi32 = ctypes.windll.advapi32
kernel32 = ctypes.windll.kernel32

# Define Structures
class CRYPT_KEY_PROV_INFO(ctypes.Structure):
    _fields_ = [
        ("pwszContainerName", ctypes.c_wchar_p),
        ("pwszProvName", ctypes.c_wchar_p),
        ("dwProvType", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("cProvParam", wintypes.DWORD),
        ("rgProvParam", ctypes.c_void_p),
        ("dwKeySpec", wintypes.DWORD),
    ]

class CERT_CONTEXT(ctypes.Structure):
    _fields_ = [
        ("dwCertEncodingType", wintypes.DWORD),
        ("pbCertEncoded", ctypes.POINTER(wintypes.BYTE)),
        ("cbCertEncoded", wintypes.DWORD),
        ("pCertInfo", ctypes.c_void_p),
        ("hCertStore", ctypes.c_void_p),
    ]

class CRYPT_HASH_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte))
    ]

# Setup ctypes signatures
crypt32.CertOpenStore.argtypes = [
    ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p
]
crypt32.CertOpenStore.restype = ctypes.c_void_p

crypt32.CertFindCertificateInStore.argtypes = [
    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, 
    ctypes.c_void_p, ctypes.c_void_p
]
crypt32.CertFindCertificateInStore.restype = ctypes.POINTER(CERT_CONTEXT)

crypt32.CertGetCertificateContextProperty.argtypes = [
    ctypes.POINTER(CERT_CONTEXT), wintypes.DWORD, ctypes.c_void_p, 
    ctypes.POINTER(wintypes.DWORD)
]
crypt32.CertGetCertificateContextProperty.restype = wintypes.BOOL

crypt32.CertFreeCertificateContext.argtypes = [ctypes.POINTER(CERT_CONTEXT)]
crypt32.CertFreeCertificateContext.restype = wintypes.BOOL

crypt32.CertCloseStore.argtypes = [ctypes.c_void_p, wintypes.DWORD]
crypt32.CertCloseStore.restype = wintypes.BOOL


class USBTokenKey:
    """Wrapper class for USB token signing with automatic PIN injection"""
    
    def __init__(self, container, provider, pin):
        self.container_name = container
        self.csp_provider = provider
        self.pin = pin
        self.hprov = None
        
    def sign(self, data, padding=None, algorithm=None):
        """Sign data using USB token with automatic PIN"""
        print("\n[TOKEN] Signing with USB token (automatic PIN)...")
        print(f"    Data length: {len(data)} bytes")

        hprov = ctypes.c_void_p()
        
        # Try acquiring context with SILENT flag first
        result = advapi32.CryptAcquireContextW(
            ctypes.byref(hprov),
            self.container_name,
            self.csp_provider,
            PROV_RSA_FULL,
            CRYPT_SILENT
        )

        if not result:
            # SILENT failed, try normal mode
            result = advapi32.CryptAcquireContextW(
                ctypes.byref(hprov),
                self.container_name,
                self.csp_provider,
                PROV_RSA_FULL,
                0
            )
            
            if not result:
                error = kernel32.GetLastError()
                raise Exception(f"Failed to acquire CSP context. Error: {error}")

        print("    [OK] CSP context acquired")

        # Inject PIN programmatically
        if self.pin:
            print("    [INFO] Injecting PIN...")
            pin_bytes = self.pin.encode('utf-8')
            
            # Try PP_KEYEXCHANGE_PIN first (most common for signing)
            result = advapi32.CryptSetProvParam(
                hprov,
                PP_KEYEXCHANGE_PIN,
                pin_bytes,
                0
            )
            
            if result:
                print("    [OK] PIN set successfully (PP_KEYEXCHANGE_PIN)")
            else:
                # Fallback to PP_SIGNATURE_PIN
                result = advapi32.CryptSetProvParam(
                    hprov,
                    PP_SIGNATURE_PIN,
                    pin_bytes,
                    0
                )
                if result:
                    print("    [OK] PIN set successfully (PP_SIGNATURE_PIN)")
                else:
                    error = kernel32.GetLastError()
                    print(f"    [WARNING] Failed to set PIN (error {error})")
                    print(f"    [WARNING] You may be prompted for PIN by token")

        try:
            # Create hash object
            hhash = ctypes.c_void_p()
            if not advapi32.CryptCreateHash(hprov, CALG_SHA_256, 0, 0, ctypes.byref(hhash)):
                error = kernel32.GetLastError()
                raise Exception(f"Failed to create hash. Error: {error}")

            # Hash the data
            data_buffer = ctypes.create_string_buffer(bytes(data), len(data))
            if not advapi32.CryptHashData(hhash, data_buffer, len(data), 0):
                error = kernel32.GetLastError()
                advapi32.CryptDestroyHash(hhash)
                raise Exception(f"Failed to hash data. Error: {error}")

            print(f"    [OK] Data hashed ({len(data)} bytes → SHA256)")
            
            # Get signature size
            sig_len = wintypes.DWORD(0)
            advapi32.CryptSignHashW(hhash, AT_KEYEXCHANGE, None, 0, None, ctypes.byref(sig_len))
            
            # Sign the hash
            signature = ctypes.create_string_buffer(sig_len.value)
            if not advapi32.CryptSignHashW(
                hhash, AT_KEYEXCHANGE, None, 0, signature, ctypes.byref(sig_len)
            ):
                error = kernel32.GetLastError()
                advapi32.CryptDestroyHash(hhash)
                raise Exception(f"Failed to sign hash. Error: {error}")
            
            print(f"    [OK] Signed successfully ({sig_len.value} bytes)")
            
            # Cleanup hash
            advapi32.CryptDestroyHash(hhash)
            
            # Convert Windows little-endian to RSA big-endian
            raw_sig = signature.raw[:sig_len.value]
            final_sig = bytes(raw_sig[::-1])
            
            return final_sig
            
        finally:
            # Release context
            advapi32.CryptReleaseContext(hprov, 0)


class PDFSigner:
    """PDF signing class using CSP provider and USB token with automatic PIN"""
    
    def __init__(self, config_path="config.json"):
        self.config = self.load_config(config_path)
        self.cert_context = None
        self.cert_data = None
        self.cert_object = None
        self.h_store = None
        
    def load_config(self, config_path):
        """Load configuration from JSON file"""
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        with open(config_path, 'r') as f:
            config = json.load(f)
            
        # Support both "token_pin" and "pin" field names
        if "token_pin" not in config and "pin" in config:
            config["token_pin"] = config["pin"]
            
        # Validate PIN exists
        if "token_pin" not in config:
            print("\n[WARNING] token_pin/pin not found in config.json")
            print("          You will be prompted for PIN during signing")
        
        return config
    
    def find_certificate(self):
        """Find certificate from Windows certificate store"""
        print("\n[1] Opening Windows Certificate Store...")
        
        pvPara = ctypes.c_wchar_p("My")
        h_store = crypt32.CertOpenStore(
            ctypes.c_void_p(CERT_STORE_PROV_SYSTEM),
            0,
            None,
            CERT_SYSTEM_STORE_CURRENT_USER,
            pvPara
        )
        
        if not h_store:
            error = kernel32.GetLastError()
            raise Exception(f"Failed to open certificate store. Error: {error}")
        
        print("    [OK] Certificate store opened")
        
        # Convert hash
        cert_hash = self.config["certificate"]["sha1_hash"]
        hash_bytes = bytes.fromhex(cert_hash)
        
        print(f"\n[2] Searching for certificate: {cert_hash}")
        
        hash_buffer = (ctypes.c_ubyte * len(hash_bytes)).from_buffer_copy(hash_bytes)
        hash_blob = CRYPT_HASH_BLOB(
            len(hash_bytes),
            ctypes.cast(hash_buffer, ctypes.POINTER(ctypes.c_ubyte))
        )
        
        p_blob = ctypes.byref(hash_blob)
        
        p_cert_ctx = crypt32.CertFindCertificateInStore(
            h_store,
            X509_ASN_ENCODING | PKCS_7_ASN_ENCODING,
            0,
            CERT_FIND_HASH,
            p_blob,
            None
        )
        
        if not p_cert_ctx:
            crypt32.CertCloseStore(h_store, 0)
            raise Exception(f"Certificate not found with hash: {cert_hash}")
        
        print("    [OK] Certificate found!")
        
        ctx = p_cert_ctx.contents
        cert_ptr = ctypes.cast(ctx.pbCertEncoded, ctypes.c_void_p)
        cert_bytes = ctypes.string_at(cert_ptr, ctx.cbCertEncoded)
        
        cert = x509.load_der_x509_certificate(cert_bytes, default_backend())
        
        print(f"\n[3] Certificate Details:")
        print(f"    Subject: {cert.subject.rfc4514_string()}")
        print(f"    Serial: {hex(cert.serial_number).upper()}")
        print(f"    Valid: {cert.not_valid_before_utc} to {cert.not_valid_after_utc}")
        
        # Get provider info
        pcbData = wintypes.DWORD(0)
        if crypt32.CertGetCertificateContextProperty(
            p_cert_ctx, CERT_KEY_PROV_INFO_PROP_ID, None, ctypes.byref(pcbData)
        ):
            buff = (ctypes.c_ubyte * pcbData.value)()
            if crypt32.CertGetCertificateContextProperty(
                p_cert_ctx, CERT_KEY_PROV_INFO_PROP_ID, ctypes.byref(buff), ctypes.byref(pcbData)
            ):
                raw = (ctypes.c_char * pcbData.value).from_buffer(buff)
                info = CRYPT_KEY_PROV_INFO.from_buffer_copy(raw)
                print(f"    Container: {info.pwszContainerName}")
                print(f"    Provider: {info.pwszProvName}")
        
        self.cert_context = p_cert_ctx
        self.cert_data = cert_bytes
        self.cert_object = cert
        self.h_store = h_store
        
        return cert
    
    def validate_and_repair_pdf(self, pdf_data):
        """Validate and repair PDF structure, return page count"""
        print("\n[4] Validating input PDF...")
        
        if not pdf_data.startswith(b'%PDF-'):
            raise Exception("Invalid PDF - missing %PDF- header")
        print("    ✓ PDF header valid")
        
        num_pages = 1  # Default to 1 page if detection fails
        repaired_data = pdf_data
        
        try:
            # Try to read with PyPDF2
            reader = PdfReader(io.BytesIO(pdf_data))
            num_pages = len(reader.pages)
            print(f"    ✓ PDF structure valid ({num_pages} pages)")
            
            # Check for EOF marker position
            eof_pos = pdf_data.rfind(b'%%EOF')
            if eof_pos == -1:
                print("    ⚠ Warning: No %%EOF marker found")
            else:
                # Check if there's extra data after EOF
                after_eof = pdf_data[eof_pos + 5:].strip()
                if len(after_eof) > 0:
                    print(f"    ⚠ Warning: {len(after_eof)} bytes after EOF marker")
                    print("    → Repairing PDF structure...")
                    
                    # Repair: Remove everything after the last %%EOF
                    repaired_data = pdf_data[:eof_pos + 5] + b'\n'
                    print("    ✓ PDF repaired - extra data removed")
                else:
                    print("    ✓ EOF marker valid")
                    
        except Exception as e:
            print(f"    ⚠ Warning: PyPDF2 parse issue: {e}")
            print("    → Attempting to repair PDF...")
            
            # Try to repair by finding and trimming to last %%EOF
            eof_pos = pdf_data.rfind(b'%%EOF')
            if eof_pos != -1:
                repaired_data = pdf_data[:eof_pos + 5] + b'\n'
                print("    ✓ PDF repaired")
                
                # Try reading again
                try:
                    reader = PdfReader(io.BytesIO(repaired_data))
                    num_pages = len(reader.pages)
                    print(f"    ✓ Repaired PDF valid ({num_pages} pages)")
                except:
                    print("    → Proceeding with original data")
                    repaired_data = pdf_data
            else:
                print("    → Proceeding anyway - endesive may handle it")
        
        return repaired_data, num_pages
    
    def sign_pdf_data(self, pdf_data, num_pages):
        """Sign PDF data using CSP provider with automatic PIN"""
        if not self.cert_object:
            raise Exception("Certificate not found. Call find_certificate() first.")
        
        print("\n[5] Configuring signature parameters...")
        
        container_name = self.config["certificate"]["container_name"]
        csp_provider = self.config["providers"]["csp_name"]
        pin = self.config.get("token_pin", "")
        
        print(f"    Container: {container_name}")
        print(f"    Provider: {csp_provider}")
        print(f"    PIN mode: {'Automatic' if pin else 'Manual (will prompt)'}")
        
        # Create USB token key wrapper with PIN
        usb_key = USBTokenKey(container_name, csp_provider, pin)
        
        # Get timezone offset
        import time
        if time.daylight and time.localtime().tm_isdst > 0:
            utc_offset_seconds = -time.altzone
        else:
            utc_offset_seconds = -time.timezone
        
        utc_offset_hours = abs(utc_offset_seconds) // 3600
        utc_offset_minutes = (abs(utc_offset_seconds) % 3600) // 60
        offset_sign = '+' if utc_offset_seconds >= 0 else '-'
        
        date = datetime.now().strftime("D:%Y%m%d%H%M%S") + f"{offset_sign}{utc_offset_hours:02d}'{utc_offset_minutes:02d}'"
        print(f"    Signing timestamp: {date}")
        
        # Get signature position
        sig_x = self.config["signing"]["signature_position"]["x"]
        sig_y = self.config["signing"]["signature_position"]["y"]
        sig_w = self.config["signing"]["signature_position"]["width"]
        sig_h = self.config["signing"]["signature_position"]["height"]

        # Determine which page to sign based on config
        config_page = self.config["signing"]["signature_position"]["page"]

        if config_page == -1:
            # Special case: last page
            sig_page = -1
            print(f"    Signing on LAST page (config: {config_page})")
        else:
            # Convert 1-indexed config page to 0-indexed endesive page
            sig_page = config_page - 1

            # Ensure page is within valid range
            if sig_page >= num_pages:
                print(f"    ⚠ Warning: Requested page {config_page} exceeds total pages {num_pages}, using last page")
                sig_page = num_pages - 1
            elif sig_page < 0:
                print(f"    ⚠ Warning: Invalid page {config_page}, using first page")
                sig_page = 0

            print(f"    Signing on page {config_page} (index: {sig_page}, total pages: {num_pages})")
        
        # Extract signer name (CN) from certificate
        cert_subject = self.cert_object.subject
        signer_name = None
        for attribute in cert_subject:
            if attribute.oid._name == 'commonName':
                signer_name = attribute.value
                break
        
        if not signer_name:
            signer_name = self.config['certificate']['subject']
        
        # Get full DN (Distinguished Name) from certificate
        dn_string = cert_subject.rfc4514_string()
        
        # Format date as: 2025.12.01 11:16:00 +05'30'
        import time
        now = datetime.now()
        if time.daylight and time.localtime().tm_isdst > 0:
            utc_offset_seconds = -time.altzone
        else:
            utc_offset_seconds = -time.timezone
        
        utc_offset_hours = abs(utc_offset_seconds) // 3600
        utc_offset_minutes = (abs(utc_offset_seconds) % 3600) // 60
        offset_sign = '+' if utc_offset_seconds >= 0 else '-'
        
        display_date = now.strftime("%Y.%m.%d %H:%M:%S") + f" {offset_sign}{utc_offset_hours:02d}'{utc_offset_minutes:02d}'"
        
        sig_reason = self.config["signing"]["signature_reason"]
        sig_location = self.config["signing"]["signature_location"]
        
        # Create signature text in new format
        sig_text = f"""Digitally signed by {signer_name}
DN: {dn_string}
Date: {display_date}"""
        
        dct = {
            "aligned": 8192,
            "sigflags": 3,
            "sigflagsft": 132,
            "sigpage": sig_page,
            "sigfield": "Signature1",
            "auto_sigfield": True,
            "sigandcertify": False,
            "signaturebox": (sig_x, sig_y, sig_x + sig_w, sig_y + sig_h),
            "signature": sig_text,
            "contact": self.config["certificate"].get("email", ""),
            "location": sig_location,
            "signingdate": date,
            "reason": sig_reason,
            "text": {
                "fontsize": self.config["signing"]["signature_appearance"].get("font_size", 8),
                "textalign": "left",
                "linespacing": 1.2,
            },
        }
        
        print(f"\n[6] Signing PDF with endesive...")
        
        tsa_url = None
        if self.config.get("timestamp", {}).get("enabled", False):
            tsa_url = self.config["timestamp"].get("url")
            if tsa_url:
                print(f"    Timestamp server: {tsa_url}")
        
        try:
            signature_increment = cms.sign(
                pdf_data,
                dct,
                usb_key,
                self.cert_object,
                [],
                "sha256",
                None,
                tsa_url
            )
            
            if tsa_url:
                print("    [OK] PDF signed with timestamp!")
            else:
                print("    [OK] PDF signed successfully!")
            
            signed_data = pdf_data + signature_increment
            
            print(f"    Original PDF: {len(pdf_data):,} bytes")
            print(f"    Signature increment: {len(signature_increment):,} bytes")
            print(f"    Total signed PDF: {len(signed_data):,} bytes")
            
            return signed_data
            
        except Exception as e:
            print(f"    [ERROR] Signing failed: {e}")
            raise
    
    def sign_file(self, input_path, output_path=None):
        """Sign a PDF file"""
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"Input file not found: {input_path}")
        
        if output_path is None:
            base, ext = os.path.splitext(input_path)
            output_path = f"{base}_signed{ext}"
        
        print(f"\n{'='*70}")
        print(f"  PDF SIGNING UTILITY - AUTOMATIC PIN VERSION")
        print(f"{'='*70}")
        print(f"\nInput:  {input_path}")
        print(f"Output: {output_path}")
        
        self.find_certificate()
        
        with open(input_path, 'rb') as f:
            pdf_data = f.read()
        
        if not pdf_data.startswith(b'%PDF-'):
            raise Exception("Invalid PDF file - missing PDF header")
        
        print(f"\nInput PDF size: {len(pdf_data):,} bytes")
        
        validated_pdf, num_pages = self.validate_and_repair_pdf(pdf_data)
        signed_data = self.sign_pdf_data(validated_pdf, num_pages)
        
        print("\n[7] Verifying signed PDF structure...")
        if not signed_data.startswith(b'%PDF-'):
            raise Exception("FATAL: Signed PDF is corrupted!")
        print("    ✓ PDF header preserved")
        
        if len(signed_data) <= len(pdf_data):
            print(f"    ⚠ Warning: Signed PDF not larger than original")
        else:
            print(f"    ✓ Signature added ({len(signed_data) - len(pdf_data):,} bytes)")
        
        with open(output_path, 'wb') as f:
            f.write(signed_data)
        
        print(f"\n{'='*70}")
        print(f"  SUCCESS: PDF SIGNED!")
        print(f"{'='*70}")
        print(f"\nSigned PDF: {output_path}")
        print(f"File size: {len(signed_data):,} bytes")
        
        print("\n[8] Final validation check...")
        try:
            with open(output_path, 'rb') as f:
                reader = PdfReader(f)
                num_pages = len(reader.pages)
            print(f"    ✓ PDF can be opened ({num_pages} pages)")
            print(f"    ✓ Ready to view in PDF readers!")
        except Exception as e:
            print(f"    ⚠ PyPDF2 validation note: {e}")
            print(f"    → Try opening in Adobe Reader")
        
        return output_path
    
    def sign_pdf_bytes(self, pdf_data):
        """Sign PDF data in memory and return signed bytes"""
        print(f"\n{'='*70}")
        print(f"  PDF SIGNING UTILITY - API MODE")
        print(f"{'='*70}")
        print(f"\nInput PDF size: {len(pdf_data):,} bytes")
        
        if not pdf_data.startswith(b'%PDF-'):
            raise Exception("Invalid PDF data - missing PDF header")
        
        # Initialize certificate if not already done
        if not self.cert_object:
            self.find_certificate()
        
        validated_pdf, num_pages = self.validate_and_repair_pdf(pdf_data)
        signed_data = self.sign_pdf_data(validated_pdf, num_pages)
        
        print("\n[7] Verifying signed PDF structure...")
        if not signed_data.startswith(b'%PDF-'):
            raise Exception("FATAL: Signed PDF is corrupted!")
        print("    ✓ PDF header preserved")
        
        if len(signed_data) <= len(pdf_data):
            print(f"    ⚠ Warning: Signed PDF not larger than original")
        else:
            print(f"    ✓ Signature added ({len(signed_data) - len(pdf_data):,} bytes)")
        
        print(f"\n{'='*70}")
        print(f"  SUCCESS: PDF SIGNED!")
        print(f"{'='*70}")
        print(f"Signed PDF size: {len(signed_data):,} bytes")
        
        return signed_data
    
    def cleanup(self):
        """Cleanup resources"""
        if self.cert_context:
            try:
                crypt32.CertFreeCertificateContext(self.cert_context)
            except:
                pass
        if self.h_store:
            try:
                crypt32.CertCloseStore(self.h_store, 0)
            except:
                pass


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("\nUsage: python sign_pdf.py <input_pdf> [output_pdf]")
        print("\nExample:")
        print("  python sign_pdf.py document.pdf")
        print("  python sign_pdf.py document.pdf signed.pdf")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None
    
    try:
        signer = PDFSigner()
        signer.sign_file(input_file, output_file)
        signer.cleanup()
    except Exception as e:
        print(f"\n[ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
