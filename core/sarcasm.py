def sarcasm_uncertainty(text: str) -> float:
    # sarcasm -> triggers clarification instead of assumption
    t = text.lower()
    markers = ["yeah right","sureee","sure...","nice","greattt","wow","totally","as if","okayy sure"]
    score = 0.0
    for m in markers:
        if m in t:
            score += 0.35
    if "??" in text or "!!!" in text:
        score += 0.15
    if "lol" in t and ("fine" in t or "sure" in t):
        score += 0.2
    return min(1.0, score)
