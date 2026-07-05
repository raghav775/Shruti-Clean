def update_reaction_learning(profile: dict, user_text: str, assistant_reply: str = "") -> dict:
    return update_reaction_model(profile, user_text)

def update_reaction_model(profile: dict, user_text: str):
    t = user_text.lower()
    rm = profile["reaction_model"]

    confused = any(x in t for x in ["confused", "not clear", "didn't get", "dont understand", "what do you mean"])
    happy = any(x in t for x in ["thanks", "got it", "yes", "exactly", "perfect", "helped"])
    overwhelmed = any(x in t for x in ["too much", "overwhelmed", "long", "tired"])

    if confused:
        rm["prefer_steps"] += 0.2
        rm["prefer_short"] += 0.15
    if overwhelmed:
        rm["prefer_short"] += 0.25
    if happy:
        rm["prefer_mirror"] += 0.1
        rm["prefer_microgoal"] += 0.1

    # clamp
    for k in rm:
        rm[k] = max(0.7, min(2.5, rm[k]))

    # map to preferences gently (stable core)
    if rm["prefer_steps"] > 1.3:
        profile["preferences"]["format"] = "steps"
    if rm["prefer_short"] > 1.3:
        profile["preferences"]["response_style"] = "short"

    return profile
