from core.multilingual import detect_lang
from core.sarcasm import sarcasm_uncertainty
from core.safety import distress_level

def plan(profile: dict, user_text: str) -> dict:
    lang_mode = profile.get("preferences", {}).get("language_mode", "auto")
    lang = detect_lang(user_text) if lang_mode == "auto" else lang_mode

    distress = distress_level(user_text)
    sarcasm_u = sarcasm_uncertainty(user_text)

    # one safe question policy
    question_allowed = 0 if distress >= 2 else 1

    # keep short if distress OR preference short
    short_mode = profile.get("preferences", {}).get("response_style") == "short" or distress >= 1

    return {
        "lang": lang,
        "distress": distress,
        "sarcasm_uncertainty": sarcasm_u,
        "question_allowed": question_allowed,
        "short_mode": short_mode
    }
