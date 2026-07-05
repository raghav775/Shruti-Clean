from datetime import datetime
import math

def _parse(ts: str):
    return datetime.fromisoformat(ts.replace("Z",""))

def decay_strength(strength: float, last_seen_iso: str, half_life_days: int, min_strength: float) -> float:
    try:
        last = _parse(last_seen_iso)
    except:
        return strength
    now = datetime.utcnow()
    days = max(0.0, (now - last).total_seconds() / 86400.0)
    if half_life_days <= 0:
        return strength
    factor = math.pow(0.5, days / half_life_days)
    new_strength = strength * factor
    return max(min_strength, new_strength)
