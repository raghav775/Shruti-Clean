"""
auth.py — Simple file-based authentication for Shruti
Uses a local JSON file + Werkzeug password hashing.
100% free, no database, no external service.
"""
import os
import json
import re
import time
from werkzeug.security import generate_password_hash, check_password_hash
from config import settings

# ── Brute-force protection (in-memory, resets on restart) ────────
# Tracks failed attempts per username. After 5 failures, 30-second lockout.
_failed: dict = {}   # username.lower() -> {"count": int, "locked_until": float}
_MAX_ATTEMPTS = 5
_LOCKOUT_SECS = 30

def _check_lockout(username: str) -> tuple[bool, int]:
    """Returns (is_locked, seconds_remaining)."""
    key = username.lower()
    entry = _failed.get(key)
    if not entry:
        return False, 0
    if entry["count"] >= _MAX_ATTEMPTS:
        remaining = entry["locked_until"] - time.time()
        if remaining > 0:
            return True, int(remaining) + 1
        else:
            _failed.pop(key, None)  # lockout expired
    return False, 0

def _record_failure(username: str):
    key = username.lower()
    entry = _failed.setdefault(key, {"count": 0, "locked_until": 0.0})
    entry["count"] += 1
    if entry["count"] >= _MAX_ATTEMPTS:
        entry["locked_until"] = time.time() + _LOCKOUT_SECS

def _clear_failures(username: str):
    _failed.pop(username.lower(), None)

USERS_FILE = os.path.join(settings.DATA_DIR, "users.json")


def _load_users() -> dict:
    """Load all users from the JSON file."""
    os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)
    if not os.path.exists(USERS_FILE):
        return {}
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}


def _save_users(users: dict) -> None:
    """Persist all users to the JSON file."""
    os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)


def _valid_username(username: str) -> bool:
    """Only allow alphanumeric + underscores, 3-30 chars."""
    return bool(re.match(r'^[a-zA-Z0-9_]{3,30}$', username))


def register_user(username: str, password: str, confirm: str) -> tuple[bool, str]:
    """
    Register a new user.
    Returns (success: bool, message: str)
    """
    username = username.strip()

    if not username or not password:
        return False, "Username and password are required."

    if not _valid_username(username):
        return False, "Username must be 3–30 characters: letters, numbers, and underscores only."

    if len(password) < 6:
        return False, "Password must be at least 6 characters."

    if password != confirm:
        return False, "Passwords don't match."

    users = _load_users()

    if username.lower() in {u.lower() for u in users}:
        return False, "That username is already taken. Try a different one."

    users[username] = {
        "password_hash": generate_password_hash(password),
        "created_at": __import__("datetime").datetime.utcnow().isoformat(),
    }
    _save_users(users)
    return True, f"Account created! Welcome, {username} 🎉"


def verify_user(username: str, password: str) -> tuple[bool, str]:
    """
    Check username + password.
    Returns (success: bool, error_message: str)
    """
    username = username.strip()

    locked, secs = _check_lockout(username)
    if locked:
        return False, f"Too many failed attempts. Try again in {secs} seconds."

    users = _load_users()
    match = next((u for u in users if u.lower() == username.lower()), None)

    if not match or not check_password_hash(users[match]["password_hash"], password):
        _record_failure(username)
        locked, secs = _check_lockout(username)
        if locked:
            return False, f"Too many failed attempts. Account locked for {secs} seconds."
        return False, "Incorrect username or password. Please try again."

    _clear_failures(username)
    return True, ""


def user_exists() -> bool:
    """Return True if at least one user has been registered."""
    return bool(_load_users())
