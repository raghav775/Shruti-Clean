def distress_level(text: str) -> int:
    t = text.lower()
    severe = ["i want to die","kill myself","end it","no reason to live"]
    high = ["i can't take it","i am done","nothing matters","i hate myself"]
    mild = ["stressed","anxious","overwhelmed","panic","scared","pressure"]

    if any(x in t for x in severe):
        return 3
    if any(x in t for x in high):
        return 2
    if any(x in t for x in mild):
        return 1
    return 0

def anti_dependency_bridge(level: int) -> str:
    if level >= 2:
        return ("You deserve real-world support too — "
                "if you can, consider talking to a trusted friend/family/mentor. "
                "We can plan what to say in one simple line.")
    return ""
