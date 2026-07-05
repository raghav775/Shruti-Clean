import re

ABSOLUTE_PATTERNS = [
    r"you (are|have) definitely",
    r"this means you (are|have)",
    r"you (must|need) to",
    r"i diagnosed",
]

def apply_truth_filter(text: str) -> str:
    softened = text
    for p in ABSOLUTE_PATTERNS:
        softened = re.sub(p, "it may be that you", softened, flags=re.IGNORECASE)

    # remove too-therapy jargon
    replacements = {
        "diagnosis": "understanding",
        "clinical": "practical",
        "symptoms": "patterns",
        "treatment": "support",
    }
    for a,b in replacements.items():
        softened = softened.replace(a, b)

    # soften imperatives
    softened = softened.replace("You should", "Maybe you could")
    softened = softened.replace("Do this", "We can try this")

    return softened.strip()
