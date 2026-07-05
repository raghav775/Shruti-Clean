import os
import json
from datetime import datetime

from config import Settings
from core.brain import ollama_generate
from core.planner import plan as plan_response_layers
from core.truth_filter import apply_truth_filter
from core.multilingual import detect_lang as detect_language
from core.sarcasm import sarcasm_uncertainty as sarcasm_check
from core.mirror_guide import build_mirror_guide

from memory.store import load_profile, save_profile, decay as apply_memory_decay
from memory.reaction_learning import update_reaction_learning

settings = Settings()



# -----------------------------
# Helpers
# -----------------------------

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def extract_last_question(text: str):
    """
    Extract the LAST question from assistant reply (if any).
    Used to store pending_question to avoid repeated main-question loops.
    """
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    for line in reversed(lines):
        if line.endswith("?"):
            return line
    return None


def is_command(msg: str) -> bool:
    return msg.strip().startswith("/")


def print_header(profile: dict):
    assistant_name = profile.get("assistant", {}).get("name", "Companion")
    user_name = profile.get("name", "Friend")

    print("\n" + "=" * 55)
    print(f"{assistant_name} 🤍 (private comfort AI)  |  User: {user_name}")
    print("=" * 55 + "\n")


def show_help():
    print("\n✅ Commands you can use anytime:")
    print("  /help")
    print("  /exit")
    print("  /remember")
    print("  /export")
    print("  /privacy")
    print("  /delete all")
    print("  /forget last")
    print("  /reflect")
    print("  /timeline")
    print("\n✅ Boundaries:")
    print("  /boundaries")
    print("  /boundary add <text>")
    print("  /boundary del <id>")
    print("\n")


def handle_command(cmd: str, profile: dict):
    cmd = cmd.strip()

    if cmd == "/help":
        show_help()
        return profile, True

    if cmd == "/privacy":
        print("\n🔒 Privacy:")
        print("• Your data is stored locally (encrypted in your project folder).")
        print("• You can delete it anytime using /delete all.")
        print("• You control what gets remembered.\n")
        return profile, True

    if cmd == "/remember":
        mems = profile.get("memories", [])
        if not mems:
            print("\n🧠 No memories saved yet.\n")
        else:
            print("\n🧠 Saved memories:")
            for m in mems[-20:]:
                print(f"- [{m['id']}] ({m['type']}) {m['text']} | strength={m.get('strength', 1):.2f}")
            print()
        return profile, True

    if cmd == "/export":
        export_path = "data/export_profile.json"
        os.makedirs("data", exist_ok=True)
        with open(export_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2, ensure_ascii=False)
        print(f"\n✅ Exported profile to: {export_path}\n")
        return profile, True

    if cmd == "/delete all":
        print("\n✅ Deleting everything (fresh reset)...\n")

        profile.clear()

        profile.update({
            "name": "",
            "assistant": {"name": "Companion"},
            "preferences": {
                "tone": "comfort",
                "response_style": "short",
                "format": "natural",
                "one_safe_question_policy": True
            },
            "state": {
                "pending_question": None,
                "pending_intent": None,
                "pending_topic": None
            },
            "memories": [],
            "boundaries": [],
            "daily_reflection": [],
            "growth_timeline": [],
            "reaction_learning": {
                "prefers_steps": 0.0,
                "prefers_short": 0.0,
                "dislikes_too_many_questions": 0.0
            },
            "conversation_log": []
        })

        save_profile(profile)
        return profile, True

    if cmd == "/forget last":
        mems = profile.get("memories", [])
        if mems:
            removed = mems.pop()
            print(f"\n✅ Forgot last memory: {removed['text']}\n")
            save_profile(profile)
        else:
            print("\n🧠 No memories to forget.\n")
        return profile, True

    if cmd == "/reflect":
        print("\n🌙 Daily Reflection (2 questions only):")
        print("1) What was one small win today?")
        print("2) What drained you the most today?")
        print("(You can answer normally in chat.)\n")
        return profile, True

    if cmd == "/timeline":
        tl = profile.get("growth_timeline", [])
        if not tl:
            print("\n📈 Timeline is empty right now. Keep talking, it will build naturally.\n")
        else:
            print("\n📈 Your Growth Timeline (latest):")
            for t in tl[-10:]:
                print(f"- {t['time']} :: {t['text']}")
            print()
        return profile, True

    if cmd == "/boundaries":
        b = profile.get("boundaries", [])
        if not b:
            print("\n🧱 No boundaries set yet.\n")
        else:
            print("\n🧱 Boundaries:")
            for item in b:
                print(f"- [{item['id']}] {item['text']}")
            print()
        return profile, True

    if cmd.startswith("/boundary add"):
        text = cmd.replace("/boundary add", "").strip()
        if not text:
            print("\n❌ Please provide a boundary text.\n")
            return profile, True

        item = {"id": f"b{len(profile.get('boundaries', [])) + 1}", "text": text}
        profile.setdefault("boundaries", []).append(item)
        save_profile(profile)
        print("\n✅ Boundary saved.\n")
        return profile, True

    if cmd.startswith("/boundary del"):
        bid = cmd.replace("/boundary del", "").strip()
        if not bid:
            print("\n❌ Please provide boundary id.\n")
            return profile, True

        bounds = profile.get("boundaries", [])
        profile["boundaries"] = [x for x in bounds if x["id"] != bid]
        save_profile(profile)
        print("\n✅ Boundary removed (if id existed).\n")
        return profile, True

    print("\n❌ Unknown command. Type /help\n")
    return profile, True


# -----------------------------
# Main
# -----------------------------

def main():
    profile = load_profile()

    # Ensure state exists (pending question memory)
    profile.setdefault("state", {
        "pending_question": None,
        "pending_intent": None,
        "pending_topic": None
    })

    # First-time setup
    if not profile.get("name"):
        print("\nHi 👋 Comfort mode is always ON.")
        profile["name"] = input("What should I call you? ").strip() or "Friend"

        profile.setdefault("assistant", {})
        profile["assistant"]["name"] = input("What name do you want to give me? ").strip() or "Companion"

        save_profile(profile)

    print_header(profile)

    assistant_name = profile.get("assistant", {}).get("name", "Companion")
    user_name = profile.get("name", "Friend")

    # Friendly starter (no interview vibe)
    print(f"{assistant_name}: I’m here 🤍 No pressure. Just talk normally.\n")
    print("Type /help for commands | /exit to leave\n")

    while True:
        user_msg = input(f"{user_name}: ").strip()

        if not user_msg:
            continue

        if user_msg.lower() in ["/exit", "exit", "quit"]:
            print(f"\n{assistant_name}: Okay. I’m here whenever you come back 🤍\n")
            break

        # Commands
        if is_command(user_msg):
            profile, handled = handle_command(user_msg, profile)
            if handled:
                continue

        # Memory decay (slow fading)
        profile = apply_memory_decay(profile)

        # Language show (English/Hindi/Hinglish)
        lang = detect_language(user_msg)

        # Sarcasm signal (soft)
        sarcasm_signal = sarcasm_check(user_msg)

        # Pending question context injection
        pending_q = profile.get("state", {}).get("pending_question")
        pending_context = ""
        if pending_q:
            pending_context = f"""
IMPORTANT CONTEXT:
You previously asked the user this question:
"{pending_q}"

The user is now answering it.
RULES:
- Do NOT ask the same question again.
- Respond naturally to their answer.
- Do not restart the topic.
"""

        # Multi-layer planning
        plan = plan_response_layers(profile, user_msg)

        # Boundaries
        boundaries = profile.get("boundaries", [])
        boundary_text = "\n".join([f"- {b['text']}" for b in boundaries]) if boundaries else "None."

        system = f"""
You are a private personal AI companion for ONE user only.
Your job is to make the user feel emotionally safe, respected, and comfortable.

CORE PERSONALITY (stable):
- Warm, calm, friendly
- NOT a therapist, NOT an interviewer
- Not robotic, no repetitive questioning
- One safe question policy: ask at most ONE question total
- Sometimes ask ZERO questions (especially if user already explained a lot)

STRICT SAFETY RULES:
- Never diagnose any condition (autism/dyslexia/ADHD etc).
- Never claim you are sure about the user's mental state.
- If user seems overwhelmed, be gentler and reduce questions.

BOUNDARIES to respect:
{boundary_text}

LANGUAGE MODE:
User language detected = {lang}
If Hinglish, respond in natural Hinglish.

SARCASM SIGNAL (internal):
{sarcasm_signal}

STYLE PLAN:
- short_mode: {plan.get('short_mode')}
- format: {profile.get('preferences',{}).get('format','natural')}
- question_allowed: {plan.get('question_allowed')}
- lang: {plan.get('lang')}
- distress: {plan.get('distress')}
"""

        prompt = f"""
{system}

{pending_context}

USER SAID:
{user_msg}

RESPONSE INSTRUCTIONS:
- Be natural, like a friend who listens well.
- Do NOT keep asking follow-ups repeatedly.
- If the user answered the pending question, acknowledge it fully.
- If you ask a question, ask ONLY ONE small soft question.
- If confused, ask ONE clarification instead of resetting topic.
- Avoid "what do you want to talk about?" style lines.

Reply now:
"""

        # Call local LLM (Ollama)
        raw = ollama_generate(prompt, model=settings.OLLAMA_MODEL)

        # Truth filter
        filtered = apply_truth_filter(raw)

        # Mirror → Guide wrapper (only if needed)
        final = build_mirror_guide(profile, user_msg, filtered, plan)

        # Reaction learning
        profile = update_reaction_learning(profile, user_msg, final)

        # Store pending question if assistant asked any question
        q = extract_last_question(final)
        if q and plan.get("question_allowed", 1) > 0:
            profile["state"]["pending_question"] = q
            profile["state"]["pending_intent"] = "followup"
            profile["state"]["pending_topic"] = "current"
        else:
            profile["state"]["pending_question"] = None
            profile["state"]["pending_intent"] = None
            profile["state"]["pending_topic"] = None

        # Log conversation locally
        profile.setdefault("conversation_log", []).append({
            "time": now(),
            "user": user_msg,
            "assistant": final
        })

        save_profile(profile)

        print(f"\n{assistant_name}: {final}\n")


if __name__ == "__main__":
    main()
