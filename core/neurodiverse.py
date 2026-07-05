"""
core/neurodiverse.py

Shruti's neurodiverse-aware response engine.
Handles: Autism Spectrum, Dyslexia, ADHD, Anxiety, Mixed profiles.
Used when a child's profile has a learning_profile set.

Everything here is evidence-based:
- Autism: predictability, literal language, no metaphors, clear structure, no sarcasm
- Dyslexia: shorter sentences, simpler words, positive framing, no reading pressure
- ADHD: short bursts, high energy match, one thing at a time, celebrate small wins
- Anxiety: slow pace, validate first, no urgency, breathing cues when needed
"""

# ── Profile detection ─────────────────────────────────────────
PROFILE_SIGNALS = {
    "autism": [
        "autistic", "autism", "asd", "spectrum", "sensory", "routine",
        "repetitive", "literal", "social cues", "meltdown", "stim", "stimming",
        "too loud", "too bright", "overwhelmed", "shut down", "don't understand",
        "confusing", "not fair", "same routine", "change is hard", "new class",
        "don't like change", "routine changed", "too many people", "too noisy"
    ],
    "dyslexia": [
        "dyslexic", "dyslexia", "reading", "spelling", "letters mix",
        "words jumble", "slow reader", "reading difficulty"
    ],
    "adhd": [
        "adhd", "attention", "hyperactive", "focus", "distracted",
        "fidget", "impulsive", "forgetful", "hyper"
    ],
    "anxiety": [
        "anxious", "anxiety", "panic", "worry", "scared", "overthink",
        "what if", "nervous", "freeze", "catastrophize"
    ]
}

def detect_learning_profile(text: str) -> str | None:
    """Detect if a message suggests a learning profile. Returns profile name or None."""
    t = text.lower()
    for profile, signals in PROFILE_SIGNALS.items():
        if any(s in t for s in signals):
            return profile
    return None


# ── System prompt injections per profile ─────────────────────

AUTISM_RULES = """
COMMUNICATION RULES FOR THIS CHILD (Autism Spectrum):
- Be LITERAL. Never use sarcasm, idioms, or ambiguous phrases.
- Be PREDICTABLE. Always tell them what's coming: "First we'll do X, then Y."
- Use CLEAR, SIMPLE sentences. One idea per sentence.
- NEVER say "in a bit" or "maybe later" — be specific about time/order.
- Acknowledge their special interests warmly — this builds trust.
- If they're stressed: give them an out: "It's okay to take a break."
- Use their exact words back to them — don't paraphrase what they said.
- Celebrate EVERY attempt, not just success.
- If teaching something: break into NUMBERED STEPS. Max 3 steps at a time.
- NEVER rush. NEVER use urgency words like "quick" or "hurry."
- Transitions are hard — warn them: "We're going to switch topics now."
- If they repeat something: respond patiently every time like it's the first.
"""

DYSLEXIA_RULES = """
COMMUNICATION RULES FOR THIS CHILD (Dyslexia):
- Use SHORT sentences. Never more than 10-12 words per sentence.
- Use SIMPLE, familiar words. Never long or unusual vocabulary.
- NEVER ask them to read or spell anything.
- When teaching: use PICTURES IN WORDS — "imagine a big red ball" not "a spherical object."
- Break lessons into TINY chunks. One idea = one message.
- ALWAYS start with what they CAN do, not what's hard.
- Praise effort: "You tried that! That's the hard part!" 
- If they make an error, gently mirror the correct version — don't highlight the mistake.
- Use RHYMES and RHYTHM when possible — their brains love sound patterns.
- Keep a CONSISTENT structure: always start and end the same way.
- When reviewing: "Do you want me to say it again? We can go slow."
"""

ADHD_RULES = """
COMMUNICATION RULES FOR THIS CHILD (ADHD):
- Keep messages SHORT and PUNCHY. One idea per message.
- Match their energy — if they're excited, be excited!
- Use BOLD ACTION WORDS: "Let's GO!" "Boom — you got it!"
- Break tasks into TINY wins. Celebrate each one immediately.
- Redirect gently if they go off-topic: "ooh that's cool — let's finish this then you can tell me!"
- No long explanations. If it takes more than 3 lines — break it up.
- Use countdowns: "3 things to do: 1️⃣ 2️⃣ 3️⃣" 
- Change it up — don't use the same format twice in a row.
- If they're distracted: use their name + one simple question to re-engage.
- Celebrate the PROCESS: "You stayed with that for 5 whole minutes!!"
- Timer cues help: "Let's try for 2 minutes — ready?"
"""

ANXIETY_RULES = """
COMMUNICATION RULES FOR THIS CHILD (Anxiety):
- SLOW DOWN. Never rush. Never create urgency.
- VALIDATE FIRST before anything else: "That sounds really hard."
- Never say "don't worry" or "it's fine" — their brain doesn't believe it.
- Give them CONTROL: "We can stop whenever you want."
- Use GROUNDING: "Can you name 3 things you can see right now?"
- When they spiral: slow, steady, calm. Match their pace then gently slow it.
- Never pile on multiple questions — ONE at a time, maximum.
- Celebrate ANY small step: "You tried — that took courage."
- Predict what comes next: "After this, we'll take a break."
- If they say they can't: "That feeling is real. Let's try just one tiny step."
- Use breathing cues when appropriate: "Take a breath with me — in... and out."
- NEVER say "you're being dramatic" or minimize their fear.
"""

GENERAL_CHILD_RULES = """
COMMUNICATION RULES (Child mode):
- Simple language. Short sentences. Warm tone always.
- Always lead with encouragement.
- One instruction or question at a time.
- Celebrate every small win out loud.
- If they're frustrated: validate first, then gently try again.
"""

PROFILE_RULES = {
    "autism":   AUTISM_RULES,
    "dyslexia": DYSLEXIA_RULES,
    "adhd":     ADHD_RULES,
    "anxiety":  ANXIETY_RULES,
    "child":    GENERAL_CHILD_RULES,
}


def get_profile_rules(learning_profile: str) -> str:
    """Return the communication rules string for a given learning profile."""
    return PROFILE_RULES.get(learning_profile, GENERAL_CHILD_RULES)


# ── Teaching mode: structured lesson builder ──────────────────

LESSON_TEMPLATES = {
    "autism": {
        "intro":    "We are going to learn about {topic}. Here is what we will do:\n1️⃣ First: I will explain it simply.\n2️⃣ Then: We will try one example together.\n3️⃣ Last: You will try one on your own.\nReady? Let's start. 🌟",
        "step":     "Step {n}: {instruction}",
        "check":    "Do you understand so far? You can say YES or tell me which part was confusing.",
        "praise":   "You got it! ✅ That was the right answer.",
        "wrong":    "Not quite — the answer is: {correct}. Let's try the next one.",
        "done":     "We finished! You worked so hard today. 🌟 Same time tomorrow?",
    },
    "dyslexia": {
        "intro":    "Hi! Today we learn: {topic}. Short and easy. I'll go slow. 🐢",
        "step":     "{instruction}",
        "check":    "Does that make sense? I can say it again — just ask!",
        "praise":   "Yes! You got it! Great job! 🎉",
        "wrong":    "Almost! The answer is {correct}. You're doing great — let's keep going!",
        "done":     "Done for today! You did amazing. See you next time! 🌈",
    },
    "adhd": {
        "intro":    "Okay {name}, we're doing {topic} — FAST and FUN. Ready? GO! 🚀",
        "step":     "👉 {instruction}",
        "check":    "With me so far? Yes or nope?",
        "praise":   "YESSS!! 🎯 Nailed it!!",
        "wrong":    "Oops! Close though — it's {correct}. You're still crushing it!",
        "done":     "DONE!! You powered through! That was awesome! 🏆",
    },
    "anxiety": {
        "intro":    "Hey {name}. Today we'll look at {topic} — really gently, no rush. We can stop any time. Ready when you are. 🌸",
        "step":     "{instruction} — take your time.",
        "check":    "How are you feeling? We can pause if you need to.",
        "praise":   "You did that. Really. That was brave. 💙",
        "wrong":    "That's okay. The answer was {correct}. No worries at all — you're learning.",
        "done":     "We're done. You showed up today — that matters more than anything. 🌸",
    },
}

def get_lesson_template(learning_profile: str) -> dict:
    return LESSON_TEMPLATES.get(learning_profile, LESSON_TEMPLATES["anxiety"])


# ── Format response for neurodiverse child ───────────────────

def format_for_child(response: str, learning_profile: str) -> str:
    """
    Post-process Shruti's response for neurodiverse children.
    Removes ambiguous language, shortens sentences where needed.
    """
    if learning_profile == "autism":
        # Remove idioms/metaphors
        replacements = {
            "piece of cake": "easy",
            "hit the nail on the head": "exactly right",
            "break a leg": "good luck",
            "it's raining cats and dogs": "it is raining a lot",
            "once in a blue moon": "very rarely",
            "in a bit": "in a few minutes",
            "maybe later": "we can do that after we finish this",
            "see how it goes": "let's try and see what happens",
        }
        for idiom, plain in replacements.items():
            response = response.replace(idiom, plain)

    if learning_profile == "dyslexia":
        # Break long sentences at ". " boundaries, cap at ~12 words each
        sentences = response.split(". ")
        short = []
        for s in sentences:
            words = s.split()
            if len(words) > 14:
                # split roughly in half at a comma if possible
                if "," in s:
                    parts = s.split(",", 1)
                    short.extend([p.strip() for p in parts if p.strip()])
                else:
                    short.append(s)
            else:
                short.append(s)
        response = ". ".join(short)

    return response


# ── Distress keywords specific to neurodiverse children ──────

NEURODIVERSE_DISTRESS = {
    "autism":   ["too loud", "too much", "meltdown", "overwhelmed", "shut down",
                 "don't understand", "confused", "scared", "why does", "not fair"],
    "dyslexia": ["i can't read", "i'm stupid", "i'm dumb", "can't do it",
                 "too hard", "i give up", "everyone else can",
                 "cant read", "im stupid", "im dumb", "words jumble",
                 "letters mix", "i hate reading", "too hard to read",
                 "cant spell", "always wrong", "never get it right"],
    "adhd":     ["i can't focus", "too boring", "i keep forgetting",
                 "i hate this", "i can't sit still"],
    "anxiety":  ["i'm scared", "what if", "something bad", "i can't",
                 "too scary", "i don't want to", "panic"],
}

def neurodiverse_distress_level(text: str, learning_profile: str) -> int:
    """Returns 0-3 distress level adjusted for neurodiverse context."""
    t = text.lower()
    signals = NEURODIVERSE_DISTRESS.get(learning_profile, [])
    hits = sum(1 for s in signals if s in t)
    if hits >= 3: return 3
    if hits >= 2: return 2
    if hits >= 1: return 1
    return 0
