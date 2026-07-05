import os
import base64
from dataclasses import dataclass
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

@dataclass
class CryptoBundle:
    salt: bytes
    key: bytes

def derive_key(passphrase: str, salt: bytes, iterations: int) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=iterations,
    )
    return kdf.derive(passphrase.encode("utf-8"))

def init_crypto(passphrase: str, iterations: int, salt_b64: str | None = None) -> CryptoBundle:
    if salt_b64:
        salt = base64.b64decode(salt_b64.encode("utf-8"))
    else:
        salt = os.urandom(16)
    key = derive_key(passphrase, salt, iterations)
    return CryptoBundle(salt=salt, key=key)

def encrypt_json(obj: dict, key: bytes) -> dict:
    import json as _json
    aes = AESGCM(key)
    nonce = os.urandom(12)
    plaintext = _json.dumps(obj, ensure_ascii=False).encode("utf-8")
    ct = aes.encrypt(nonce, plaintext, None)
    return {
        "nonce": base64.b64encode(nonce).decode("utf-8"),
        "ct": base64.b64encode(ct).decode("utf-8"),
    }

def decrypt_json(payload: dict, key: bytes) -> dict:
    import json as _json
    aes = AESGCM(key)
    nonce = base64.b64decode(payload["nonce"])
    ct = base64.b64decode(payload["ct"])
    pt = aes.decrypt(nonce, ct, None).decode("utf-8")
    # Try JSON first (new format), fall back to ast.literal_eval (old format)
    try:
        return _json.loads(pt)
    except Exception:
        import ast
        return ast.literal_eval(pt)

def b64(x: bytes) -> str:
    return base64.b64encode(x).decode("utf-8")
