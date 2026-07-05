import os, uuid, datetime, json
from config import settings
from memory.decay import decay_strength

DEFAULT_PROFILE = {
    "name": "",
    "created_at": "",
    "preferences": {
        "tone": "comfort",
        "response_style": "short",     # short/medium/detailed
        "format": "steps",            # steps/bullets/paragraph
        "language_mode": "auto"       # auto/english/hindi/hinglish
    },
    "dontsave": False,

    "memories": [],      # consented memories only
    "boundaries": [],    # always high priority (user controls)
    "growth_timeline": [],
    "reaction_model": {
        "prefer_steps": 1.0,
        "prefer_short": 1.0,
        "prefer_mirror": 1.0,
        "prefer_microgoal": 1.0
    },
    "session": {
        "last_added_memory_id": None
    }
}

def new_profile():
    p = dict(DEFAULT_PROFILE)
    p["created_at"] = datetime.datetime.utcnow().isoformat()
    return p

def remember_score(text: str, recurrence: int, impact: int, utility: int, sensitivity: int):
    # score rubric: store if helpful and safe
    return (recurrence + impact + utility) - sensitivity

def sensitivity_estimate(text: str) -> int:
    t = text.lower()
    sensitive = ["password", "otp", "bank", "upi", "address", "aadhar", "pan", "credit card"]
    if any(x in t for x in sensitive):
        return 10
    return 0

def impact_estimate(text: str) -> int:
    t = text.lower()
    words = ["always", "every day", "again", "panic", "overwhelmed", "stressed", "proud", "win", "goal", "drained"]
    return 2 if any(w in t for w in words) else 0

def utility_estimate(text: str) -> int:
    t = text.lower()
    prefs = ["keep it short", "steps", "calm", "one question", "dont ask", "slowly"]
    return 2 if any(w in t for w in prefs) else 1

def add_boundary(profile: dict, text: str):
    b = {"id": str(uuid.uuid4())[:8], "text": text.strip(), "created_at": datetime.datetime.utcnow().isoformat()}
    profile["boundaries"].append(b)
    return b

def add_memory(profile: dict, text: str, kind: str = "consented"):
    m = {
        "id": str(uuid.uuid4())[:8],
        "text": text.strip(),
        "kind": kind,
        "strength": 1.2,
        "created_at": datetime.datetime.utcnow().isoformat(),
        "last_seen": datetime.datetime.utcnow().isoformat(),
        "sensitivity": sensitivity_estimate(text)
    }
    profile["memories"].append(m)
    profile["session"]["last_added_memory_id"] = m["id"]
    return m

def touch_memory(profile: dict, mem_id: str):
    for m in profile["memories"]:
        if m["id"] == mem_id:
            m["strength"] = min(settings.MAX_MEMORY_STRENGTH, m.get("strength", 1.0) + 0.35)
            m["last_seen"] = datetime.datetime.utcnow().isoformat()

def decay(profile: dict):
    for m in profile["memories"]:
        m["strength"] = decay_strength(m.get("strength",1.0), m.get("last_seen",""), settings.DECAY_HALF_LIFE_DAYS, settings.MIN_MEMORY_STRENGTH)
    return profile

def safe_memory_view(profile: dict, limit: int = 25):
    mems = sorted(profile["memories"], key=lambda x: x.get("strength",1.0), reverse=True)[:limit]
    return [{"id": m["id"], "strength": round(m["strength"],2), "text": m["text"][:160]} for m in mems]

def safe_boundary_view(profile: dict, limit: int = 20):
    bs = profile.get("boundaries", [])[-limit:]
    return [{"id": b["id"], "text": b["text"][:180]} for b in bs]

def delete_memory(profile: dict, mem_id: str):
    profile["memories"] = [m for m in profile["memories"] if m["id"] != mem_id]
    if profile["session"].get("last_added_memory_id") == mem_id:
        profile["session"]["last_added_memory_id"] = None

def delete_boundary(profile: dict, boundary_id: str):
    profile["boundaries"] = [b for b in profile["boundaries"] if b["id"] != boundary_id]

def delete_all(profile: dict):
    profile["memories"] = []
    profile["boundaries"] = []
    profile["growth_timeline"] = []


# ── I/O  ──────────────────────────────────────────────────
import json, os, getpass
from config import settings
from memory.encryption import init_crypto, encrypt_json, decrypt_json, b64

_crypto = None

def _get_crypto():
    global _crypto
    if _crypto is None:
        path = settings.PROFILE_PATH
        passphrase = "shruti_default_key"   # single-user device; user can change
        if os.path.exists(path):
            with open(path, "r") as f:
                raw = json.load(f)
            salt_b64 = raw.get("salt")
            _crypto = init_crypto(passphrase, settings.KDF_ITERATIONS, salt_b64)
        else:
            _crypto = init_crypto(passphrase, settings.KDF_ITERATIONS)
    return _crypto

def load_profile() -> dict:
    path = settings.PROFILE_PATH
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    if not os.path.exists(path):
        p = new_profile()
        save_profile(p)
        return p
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        crypto = _get_crypto()
        return decrypt_json(raw["payload"], crypto.key)
    except Exception:
        return new_profile()

def save_profile(profile: dict):
    path = settings.PROFILE_PATH
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    crypto = _get_crypto()
    payload = encrypt_json(profile, crypto.key)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"salt": b64(crypto.salt), "payload": payload}, f)
