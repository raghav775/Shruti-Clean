"""
Multilingual detection — works without langdetect library.
Detects: english, hindi, hinglish, mixed
"""

HINDI_WORDS = set([
    "kya","hai","nahi","haan","yaar","bhai","dost","aaj","kal",
    "karo","mera","tera","aur","lekin","toh","phir","abhi","bas",
    "ek","do","teen","ghar","pani","khana","sona","jana","aana",
    "kuch","sab","bahut","thoda","zyada","bilkul","accha","theek",
    "kaisa","kaise","kyun","kab","kahan","kitna","matlab","matlab",
    "yeh","woh","main","hum","tum","aap","unhe","inhe","mujhe",
    "chalo","arre","arrey","oye","yaar","bhai","didi","bhaiya",
    "mama","papa","mummy","daddy","ghar","school","dost","pyaar",
    "mushkil","aasaan","problem","tension","stress","exam","padhai",
    "raat","din","subah","shaam","zindagi","dil","mann","soch",
    "baat","kaam","paisa","time","waqt","baar","saal","mahina",
    "samjha","samjhi","pata","malum","lagta","lagti","laga","lagi",
    "jaana","aana","rehna","khelna","padhna","likhna","dekhna",
    "acchi","buri","sundar","pyaara","mushkil","asaan","bada","chota",
    "raha","rahi","rahe","gaya","gayi","gaye","aaya","aayi","aaye",
    "ja","aa","ruk","sun","bol","bata","dekh","soch","kar","karo",
    "alvida","tata","namaste","namaskar","shukriya","dhanyavad",
    "nhi","koi","koii","kuch","sab","unka","inka","mujhko","tumko",
    "chalta","chalti","jaa","nikal","band","khol",
])

HINGLISH_SIGNALS = [
    "yaar","bhai","arre","arrey","oye","nahi","haan","kya",
    "matlab","tension","stress","bahut","thoda","accha","theek",
    "nhi","toh","phir","abhi","bas","aaj","kal","ghar","koi",
    "chalo","suno","dekho","bolo","karo","main","hum","tum","aap",
]

def detect_lang(text: str) -> str:
    if not text or not text.strip():
        return "english"

    words = text.lower().split()
    if not words:
        return "english"

    hindi_count = sum(1 for w in words if w in HINDI_WORDS)
    total = len(words)
    hindi_ratio = hindi_count / total

    # Check for Devanagari script
    has_devanagari = any('\u0900' <= c <= '\u097F' for c in text)
    if has_devanagari:
        return "hindi"

    if hindi_ratio >= 0.5:
        return "hindi"
    elif hindi_ratio >= 0.15:
        return "hinglish"
    else:
        # Check for common Hinglish signals
        lower = text.lower()
        hinglish_hits = sum(1 for s in HINGLISH_SIGNALS if s in lower.split())
        if hinglish_hits >= 2:
            return "hinglish"
        return "english"
