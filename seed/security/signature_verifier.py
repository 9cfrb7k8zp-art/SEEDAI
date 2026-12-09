# ==========================================================
# FILE: signature_verifier.py
# PATH: seed/security/signature_verifier.py
# VERSION: 1.1 (ED25519 SAFE)
# ==========================================================

import base64
import os
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

# ----------------------------------------------------------
# Authoritative SEED Ed25519 public key
# ----------------------------------------------------------
# The private key is never read by this verifier. Main3/security
# may provision a public key file or set SEED_PUBLIC_KEY_FILE.
SEED_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_KEY_PATH = Path(
    os.environ.get("SEED_PUBLIC_KEY_FILE", SEED_ROOT / "keys" / "seed_public.key")
)

def _load_public_key():
    if not PUBLIC_KEY_PATH.is_file():
        print(f"[SignatureVerifier] Public key not configured: {PUBLIC_KEY_PATH}")
        return None
    try:
        raw = PUBLIC_KEY_PATH.read_bytes()
        key = serialization.load_pem_public_key(raw)
        if not isinstance(key, Ed25519PublicKey):
            raise TypeError("configured public key is not Ed25519")
        return key
    except Exception as e:
        print(f"[SignatureVerifier] Failed to load Ed25519 public key: {e}")
        return None

_public_key = _load_public_key()

# ----------------------------------------------------------
# VERIFY SIGNATURE
# ----------------------------------------------------------
def verify_signature(data: bytes, signature_b64: str) -> bool:
    if _public_key is None:
        print("[SignatureVerifier] No public key loaded")
        return False

    try:
        signature = base64.b64decode(signature_b64)
        _public_key.verify(signature, data)
        return True
    except InvalidSignature:
        return False
    except Exception as e:
        print(f"[SignatureVerifier] Exception during verification: {e}")
        return False
