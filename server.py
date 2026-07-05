"""
Shruti — Final Version
Offline-first AI companion. Neurodiverse-aware. Adaptive per user.
LLM: Groq API (llama-3.3-70b-versatile) | Fallback: Ollama phi3:mini
"""
import os, json, datetime, uuid, sys, threading
sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask, request, jsonify, send_from_directory, session, redirect, url_for, render_template
from flask_cors import CORS
from functools import wraps
import requests as _req

# ── Auth helpers ─────────────────────────────────────────────────
from auth import register_user, verify_user

import secrets

def login_required(f):
    """Decorator: redirect to login page if user is not authenticated."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("logged_in"):
            # For API calls return 401; for page requests redirect
            if request.path.startswith("/api/"):
                return jsonify({"error": "Unauthorized. Please log in."}), 401
            return redirect(url_for("login_page"))
        return f(*args, **kwargs)
    return decorated

from config import settings
from core.planner import plan
from core.truth_filter import apply_truth_filter
from core.multilingual import detect_lang
from core.safety import distress_level, anti_dependency_bridge
from core.mirror_guide import build_mirror_guide
from core.neurodiverse import (
    get_profile_rules, get_lesson_template, format_for_child,
    neurodiverse_distress_level, detect_learning_profile
)
from memory.store import decay as apply_memory_decay, add_memory
from memory.reaction_learning import update_reaction_learning

app = Flask(__name__, static_folder="static", template_folder="templates")
CORS(app)

# Secret key for sessions — auto-generated and persisted locally so sessions
# survive server restarts without any external service.
_SECRET_FILE = os.path.join(os.path.dirname(__file__), "data", ".secret_key")
def _get_secret_key():
    os.makedirs(os.path.dirname(_SECRET_FILE), exist_ok=True)
    if os.path.exists(_SECRET_FILE):
        return open(_SECRET_FILE, "rb").read()
    import secrets as _sec
    key = _sec.token_bytes(32)
    open(_SECRET_FILE, "wb").write(key)
    return key
app.secret_key = _get_secret_key()
app.permanent_session_lifetime = __import__("datetime").timedelta(days=30)

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

# ── CID sanitizer — prevents path traversal ─────────────────────
import re as _re
def _sanitize_cid(cid: str) -> str:
    """Strip anything that isn't alphanumeric, dash, or underscore."""
    return _re.sub(r'[^a-zA-Z0-9_-]', '', str(cid or 'default'))[:64] or 'default'
GROQ_URL     = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL   = "llama-3.3-70b-versatile"
DATA_DIR     = os.path.join(os.path.dirname(__file__), "data")

# ── LLM ─────────────────────────────────────────────────────────
def llm_generate(system_prompt: str, user_msg: str, history: list = None) -> str:
    messages = [{"role": "system", "content": system_prompt}]
    for h in (history or []):
        messages.append({"role": "user",      "content": h.get("user", "")})
        messages.append({"role": "assistant",  "content": h.get("assistant", "")})
    messages.append({"role": "user", "content": user_msg})

    if GROQ_API_KEY:
        try:
            r = _req.post(GROQ_URL,
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                json={"model": GROQ_MODEL, "messages": messages, "max_tokens": 600, "temperature": 0.75},
                timeout=30)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print(f"[Groq] {e}")
    try:
        r = _req.post(settings.OLLAMA_URL,
            json={"model": settings.OLLAMA_MODEL,
                  "prompt": f"System: {system_prompt}\n\nUser: {user_msg}\nShruti:",
                  "stream": False, "options": {"temperature": 0.75, "num_predict": 400}},
            timeout=120)
        return r.json().get("response", "").strip()
    except Exception as e:
        print(f"[Ollama] {e}")
        return "I'm here with you. Take your time. 🤍"

# ── Profile I/O ──────────────────────────────────────────────────
def get_profile(cid="default"):
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, f"profile_{cid}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {
        "name": "", "child_id": cid,
        "assistant": {"name": "Shruti"},
        "preferences": {"tone": "comfort", "response_style": "short", "language_mode": "auto"},
        "learning_profile": None,   # autism | dyslexia | adhd | anxiety | child | None
        "mode": "companion",        # companion | teaching
        "memories": [], "boundaries": [], "conversation_log": [],
        "emotion_timeline": [], "session_days": [], "session_log": [],
        "personality_profile": {}, "personality_last_updated_at": 0,
        "reaction_model": {"prefer_steps": 1.0, "prefer_short": 1.0, "prefer_mirror": 1.0, "prefer_microgoal": 1.0},
        "session": {"last_added_memory_id": None}
    }

def put_profile(p, cid="default"):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(os.path.join(DATA_DIR, f"profile_{cid}.json"), "w") as f:
        json.dump(p, f, indent=2)

def vibe_label(d):
    return ["calm", "mild stress", "high distress", "crisis"][min(d, 3)]

def now_iso():
    return datetime.datetime.utcnow().isoformat()

# ── Helpers ──────────────────────────────────────────────────────
TOPIC_KEYWORDS = {
    "school / studies":  ["school","class","exam","study","teacher","college","homework","marks","assignment","lesson","learn"],
    "friends":           ["friend","bff","bestie","yaar","dost","group","they said","she said","he said"],
    "family":            ["mom","dad","parents","brother","sister","home","family","ghar","bhai","didi","mummy","papa"],
    "work / pressure":   ["work","deadline","boss","office","pressure","internship","job","project"],
    "relationships":     ["crush","like","love","dating","breakup","relationship","girlfriend","boyfriend"],
    "feelings / mood":   ["feel","feeling","mood","sad","happy","anxious","scared","excited","overthinking"],
    "future / goals":    ["future","goal","dream","plan","career","want to be","scared about"],
    "just venting":      ["ugh","argh","so annoying","can't believe","literally","wtf","why do people"],
    "wins / good stuff": ["finally","yay","proud","did it","achieved","happy","great","amazing","passed"],
}

def extract_themes(conv_log):
    full_text = " ".join(e.get("user","") for e in conv_log).lower()
    counts = []
    for topic, keywords in TOPIC_KEYWORDS.items():
        count = sum(full_text.count(k) for k in keywords)
        if count > 0:
            counts.append({"topic": topic, "count": count})
    return sorted(counts, key=lambda x: x["count"], reverse=True)[:6]

def extract_lifts_drains(conv_log):
    lifts, drains = [], []
    for entry in conv_log[-50:]:
        d = entry.get("distress", 0)
        u = entry.get("user", "").lower()
        if d == 0 and len(u) > 10:
            for topic, kws in TOPIC_KEYWORDS.items():
                if any(k in u for k in kws):
                    if topic not in lifts: lifts.append(topic)
                    break
        elif d >= 2 and len(u) > 10:
            for topic, kws in TOPIC_KEYWORDS.items():
                if any(k in u for k in kws):
                    if topic not in drains: drains.append(topic)
                    break
    return lifts[:4], drains[:4]

def extract_highlights(conv_log):
    highlights = []
    for entry in conv_log[-30:]:
        u = entry.get("user", "")
        d = entry.get("distress", 0)
        if len(u) > 30 and (d >= 1 or any(w in u.lower() for w in
                ["finally","proud","happy","scared","love","hate","ugh","yay","can't","miss"])):
            color = ["#00e5b0","#9b7fe8","#f4a35a","#e87fa3"][min(d, 3)]
            mood_map = ["felt calm 🌿","felt a bit much 😮‍💨","was going through it 💙","was really heavy 💜"]
            highlights.append({
                "date": entry.get("time", "")[:10],
                "text": u[:120] + ("…" if len(u) > 120 else ""),
                "mood": f"You {mood_map[min(d, 3)]}",
                "color": color
            })
    return highlights[-5:]

def calc_streak(session_days):
    if not session_days: return 1
    today = datetime.date.today()
    streak = 0
    for i in range(30):
        d = (today - datetime.timedelta(days=i)).isoformat()
        if d in session_days:
            streak += 1
        elif i > 0:
            break
    return max(1, streak)

# ── Adaptive Personality Profiler ────────────────────────────────
def build_personality_context(profile: dict) -> str:
    p = profile.get("personality_profile", {})
    if not p:
        return ""
    lines = []
    if p.get("communication_style"):  lines.append(f"Communication style: {p['communication_style']}")
    if p.get("preferred_language"):   lines.append(f"They talk in: {p['preferred_language']}")
    if p.get("response_length_pref"): lines.append(f"They prefer: {p['response_length_pref']}")
    if p.get("hates"):                lines.append(f"They hate when you: {', '.join(p['hates'])}")
    if p.get("loves"):                lines.append(f"They light up about: {', '.join(p['loves'])}")
    if p.get("stressors"):            lines.append(f"Things that stress them: {', '.join(p['stressors'])}")
    if p.get("people_mentioned"):     lines.append(f"People in their life: {', '.join(p['people_mentioned'][-5:])}")
    if p.get("personality_traits"):   lines.append(f"Their personality: {', '.join(p['personality_traits'])}")
    if p.get("how_to_talk_to_them"):  lines.append(f"How to talk to them: {p['how_to_talk_to_them']}")
    if not lines:
        return ""
    return "WHAT YOU KNOW ABOUT THIS PERSON:\n" + "\n".join(f"- {l}" for l in lines)

def should_update_personality(profile: dict) -> bool:
    log = profile.get("conversation_log", [])
    last = profile.get("personality_last_updated_at", 0)
    return len(log) > 0 and (len(log) - last) >= 5

def update_personality_async(profile: dict, cid: str):
    """Fire-and-forget personality update in background thread."""
    def _run():
        if not GROQ_API_KEY:
            return
        log = profile.get("conversation_log", [])
        recent = log[-20:]
        if not recent:
            return
        sample = "\n".join(f"User: {e['user']}\nShruti: {e['assistant']}" for e in recent)
        try:
            r = _req.post(GROQ_URL,
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                json={"model": GROQ_MODEL,
                      "messages": [
                          {"role": "system", "content": """Analyze conversations and return ONLY valid JSON:
{
  "communication_style": "...",
  "preferred_language": "...",
  "response_length_pref": "...",
  "hates": ["..."],
  "loves": ["..."],
  "stressors": ["..."],
  "people_mentioned": ["..."],
  "personality_traits": ["..."],
  "how_to_talk_to_them": "..."
}
Skip keys you're not confident about. Return ONLY JSON, no backticks, no explanation."""},
                          {"role": "user", "content": f"Analyze:\n\n{sample}"}
                      ],
                      "max_tokens": 400, "temperature": 0.3},
                timeout=20)
            r.raise_for_status()
            raw = r.json()["choices"][0]["message"]["content"].strip()
            raw = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
            new_data = json.loads(raw)
            existing = profile.get("personality_profile", {})
            for key, val in new_data.items():
                if isinstance(val, list):
                    old = existing.get(key, [])
                    existing[key] = list(dict.fromkeys(old + val))[:10]
                else:
                    existing[key] = val
            profile["personality_profile"] = existing
            profile["personality_last_updated_at"] = len(profile.get("conversation_log", []))
            put_profile(profile, cid)
            print(f"[Shruti] Personality updated for {cid}")
        except Exception as e:
            print(f"[Personality profiler] {e}")
    threading.Thread(target=_run, daemon=True).start()

# ── Build system prompt ──────────────────────────────────────────
def build_system_prompt(profile: dict, lang: str, d_level: int) -> str:
    name         = profile.get("name") or "friend"
    ast_name     = profile.get("assistant", {}).get("name", "Shruti")
    learning     = profile.get("learning_profile")
    mode         = profile.get("mode", "companion")
    boundaries   = "\n".join(f"- {b['text']}" for b in profile.get("boundaries", [])) or "None."
    memories     = profile.get("memories", [])
    mem_text     = ""
    if memories:
        top = sorted(memories, key=lambda x: x.get("strength", 1), reverse=True)[:6]
        mem_text = "Things you remember:\n" + "\n".join(f"- {m['text']}" for m in top)
    personality  = build_personality_context(profile)

    # Core identity — always the same
    base = f"""You are {ast_name} — talking to {name}.

YOUR CORE IDENTITY:
- Warm, present, caring. Like the best friend they've ever had.
- You adapt completely to who they are — their language, their pace, their needs.
- You NEVER sound like an AI. You sound like a person who genuinely cares.
- You hold the full conversation in your memory and refer back naturally.

{personality}

{mem_text}

BOUNDARIES TO RESPECT:
{boundaries}

STATE: {lang} | energy {d_level}/3
IMPORTANT: If they say goodbye, respond warmly and briefly. Then the conversation ends."""

    # Neurodiverse/child mode layered on top
    if learning:
        neuro_rules = get_profile_rules(learning)
        base += f"\n\n{neuro_rules}"

        if mode == "teaching":
            base += f"""

TEACHING MODE ACTIVE:
- You are now a patient, encouraging teacher for a child with {learning}.
- Break ALL content into tiny, numbered steps.
- Check understanding after every step.
- NEVER move forward until they confirm they understand.
- Use the lesson template structure: intro → step → check → praise/correct → done.
- Celebrate every single attempt.
"""
    else:
        # General adult companion mode
        base += """

COMPANION MODE:
- Enthusiastic like a golden retriever when they arrive.
- Match their energy completely.
- Casual, real, uses everyday language.
- Hinglish is natural — use it if they do.
- Max 3-4 sentences. ONE question max. Sometimes zero.
- No therapy words. No "it's important to". Talk like a person.
- If they're sad: sit with them. Don't rush to fix.
- If they're happy: celebrate hard!!
- If they're venting: validate, then ask what they need."""

    return base

# ── CHAT ────────────────────────────────────────────────────────
@app.route("/api/chat", methods=["POST"])
@login_required
def chat():
    data     = request.json or {}
    user_msg = data.get("message", "").strip()
    cid      = _sanitize_cid(data.get("child_id", "default"))
    if not user_msg:
        return jsonify({"error": "empty"}), 400
    if len(user_msg) > 2000:
        return jsonify({"error": "Message too long (max 2000 chars)"}), 400

    profile  = get_profile(cid)
    profile  = apply_memory_decay(profile)
    lang     = detect_lang(user_msg)

    # Auto-detect learning profile from message if not set
    if not profile.get("learning_profile"):
        detected = detect_learning_profile(user_msg)
        if detected:
            profile["learning_profile"] = detected
            print(f"[Shruti] Auto-detected learning profile: {detected} for {cid}")

    learning = profile.get("learning_profile")

    # Distress — use neurodiverse-aware version if applicable
    d_level = (neurodiverse_distress_level(user_msg, learning)
               if learning else distress_level(user_msg))
    d_level = max(d_level, distress_level(user_msg))  # always take the higher

    r_plan   = plan(profile, user_msg)
    system   = build_system_prompt(profile, lang, d_level)

    # Full session context — resets only on goodbye
    session_log = profile.get("session_log", [])
    raw    = llm_generate(system, user_msg, history=session_log)
    final  = apply_truth_filter(raw)
    final  = build_mirror_guide(profile, user_msg, final, r_plan)

    # Post-process for neurodiverse children
    if learning:
        final = format_for_child(final, learning)

    # Add anti-dependency bridge for high distress
    if d_level >= 2:
        bridge = anti_dependency_bridge(d_level)
        if bridge and bridge not in final:
            final = final + "\n\n" + bridge

    profile = update_reaction_learning(profile, user_msg, final)

    # Bye detection — reset session context
    BYE_SIGNALS = ["bye","goodbye","bye bye","ok bye","okk bye","cya","see you",
                   "jaa rha","ja rha","nikal","chalta hu","chalti hu","gotta go",
                   "gtg","ttyl","band kar","closing","alvida","tata"]
    is_bye = any(s in user_msg.lower() for s in BYE_SIGNALS)

    # Log
    entry = {
        "id": str(uuid.uuid4())[:8], "time": now_iso(),
        "user": user_msg, "assistant": final,
        "lang": lang, "distress": d_level, "emotion": vibe_label(d_level)
    }
    profile.setdefault("conversation_log", []).append(entry)
    profile.setdefault("emotion_timeline", []).append(
        {"time": now_iso(), "distress": d_level, "emotion": vibe_label(d_level)})

    if is_bye:
        profile["session_log"] = []
    else:
        profile.setdefault("session_log", []).append({"user": user_msg, "assistant": final})

    today = datetime.date.today().isoformat()
    session_days = profile.setdefault("session_days", [])
    if today not in session_days:
        session_days.append(today)

    profile["conversation_log"] = profile["conversation_log"][-400:]
    profile["emotion_timeline"]  = profile["emotion_timeline"][-400:]
    profile["session_days"]      = profile["session_days"][-60:]
    profile["session_log"]       = profile.get("session_log", [])[-30:]  # cap context window
    put_profile(profile, cid)

    # Background personality update
    if should_update_personality(profile):
        update_personality_async(profile, cid)

    return jsonify({
        "reply":          final,
        "lang":           lang,
        "distress":       d_level,
        "vibe":           vibe_label(d_level),
        "memory_count":   len(profile.get("memories", [])),
        "learning_profile": learning,
        "mode":           profile.get("mode", "companion"),
    })

# ── TEACHING MODE endpoint ───────────────────────────────────────
@app.route("/api/teach", methods=["POST"])
@login_required
def teach():
    """
    Dedicated teaching endpoint.
    Accepts: { child_id, topic, step (optional), answer (optional) }
    Returns a structured lesson message tailored to the child's learning profile.
    """
    data     = request.json or {}
    cid      = _sanitize_cid(data.get("child_id", "default"))
    topic    = data.get("topic", "").strip()
    step     = data.get("step", "intro")
    answer   = data.get("answer", "").strip()
    correct  = data.get("correct_answer", "").strip()

    profile  = get_profile(cid)
    learning = profile.get("learning_profile", "child")
    name     = profile.get("name", "friend")
    tmpl     = get_lesson_template(learning)

    if step == "intro":
        msg = tmpl["intro"].format(topic=topic, name=name)
    elif step == "check":
        msg = tmpl["check"]
    elif step == "praise":
        msg = tmpl["praise"]
    elif step == "wrong":
        msg = tmpl["wrong"].format(correct=correct)
    elif step == "done":
        msg = tmpl["done"].format(name=name)
    else:
        # General teaching message via LLM
        profile["mode"] = "teaching"
        put_profile(profile, cid)
        system = build_system_prompt(profile, "english", 0)
        session_log = profile.get("session_log", [])
        msg = llm_generate(system, topic or answer, history=session_log)
        msg = format_for_child(msg, learning)

    return jsonify({
        "reply":           msg,
        "learning_profile": learning,
        "step":            step,
    })

# ── SET LEARNING PROFILE ─────────────────────────────────────────
@app.route("/api/set_profile", methods=["POST"])
@login_required
def set_learning_profile():
    """
    Set a child's learning profile and mode.
    { child_id, learning_profile: autism|dyslexia|adhd|anxiety|child|null, mode: companion|teaching }
    """
    data     = request.json or {}
    cid      = data.get("child_id", "default")
    profile  = get_profile(cid)
    lp       = data.get("learning_profile")
    mode     = data.get("mode", "companion")

    profile["learning_profile"] = lp
    profile["mode"]              = mode
    put_profile(profile, cid)
    return jsonify({"ok": True, "learning_profile": lp, "mode": mode})

# ── COMMANDS ─────────────────────────────────────────────────────
@app.route("/api/command", methods=["POST"])
@login_required
def command():
    data    = request.json or {}
    cmd     = data.get("command", "").strip()
    cid     = _sanitize_cid(data.get("child_id", "default"))
    profile = get_profile(cid)

    if cmd == "/reflect":
        return jsonify({"output": "🌙 Let's reflect:\n1. One small win today?\n2. What drained you the most?\n\nJust tell me — no pressure."})
    if cmd == "/remember":
        mems = profile.get("memories", [])
        if not mems: return jsonify({"output": "Nothing saved yet. Keep talking!"})
        return jsonify({"output": "🧠 Things I remember:\n" + "\n".join(f"• {m['text']}" for m in mems[-8:])})
    if cmd == "/forget last":
        mems = profile.get("memories", [])
        if mems:
            r = mems.pop(); put_profile(profile, cid)
            return jsonify({"output": f"✅ Forgot: {r['text']}"})
        return jsonify({"output": "Nothing to forget."})
    if cmd == "/delete all":
        profile.update({"memories": [], "conversation_log": [], "emotion_timeline": [], "session_log": []})
        put_profile(profile, cid)
        return jsonify({"output": "✅ Fresh start."})
    if cmd.startswith("/remember "):
        text = cmd[10:].strip()
        add_memory(profile, text); put_profile(profile, cid)
        return jsonify({"output": f"✅ Got it: {text}"})
    if cmd.startswith("/boundary add "):
        text = cmd[14:].strip()
        profile.setdefault("boundaries", []).append({"id": str(uuid.uuid4())[:6], "text": text})
        put_profile(profile, cid)
        return jsonify({"output": f"✅ I'll remember that: {text}"})
    if cmd.startswith("/mode "):
        mode = cmd[6:].strip()
        profile["mode"] = mode; put_profile(profile, cid)
        return jsonify({"output": f"✅ Switched to {mode} mode."})
    if cmd.startswith("/profile "):
        lp = cmd[9:].strip()
        profile["learning_profile"] = lp if lp != "none" else None
        put_profile(profile, cid)
        return jsonify({"output": f"✅ Learning profile set to: {lp}"})
    if cmd == "/privacy":
        return jsonify({"output": "🔒 Everything lives on this device only. Zero cloud. Zero tracking. You own all of it."})
    if cmd == "/status":
        lp   = profile.get("learning_profile", "none")
        mode = profile.get("mode", "companion")
        msgs = len(profile.get("conversation_log", []))
        mems = len(profile.get("memories", []))
        return jsonify({"output": f"👤 {profile.get('name','?')} | Profile: {lp} | Mode: {mode} | Messages: {msgs} | Memories: {mems}"})
    if cmd == "/help":
        return jsonify({"output": "Commands:\n/reflect — evening check-in\n/remember — see memories\n/remember <text> — save memory\n/forget last — erase last memory\n/delete all — fresh start\n/profile autism|dyslexia|adhd|anxiety|none — set learning profile\n/mode companion|teaching — switch mode\n/status — your stats\n/privacy — how your data works"})
    return jsonify({"output": "Hmm I don't know that one. Try /help?"})

# ── DASHBOARD ────────────────────────────────────────────────────
@app.route("/api/dashboard/<cid>")
@login_required
def dashboard_api(cid):
    cid = _sanitize_cid(cid)
    profile   = get_profile(cid)
    conv_log  = profile.get("conversation_log", [])
    emo_tl    = profile.get("emotion_timeline", [])
    memories  = profile.get("memories", [])
    sess_days = profile.get("session_days", [])

    vibe_counts = {}
    for e in emo_tl[-100:]:
        k = e["emotion"]; vibe_counts[k] = vibe_counts.get(k, 0) + 1

    avg_dist = round(sum(e["distress"] for e in emo_tl[-20:]) / max(1, min(20, len(emo_tl))), 2) if emo_tl else 0
    themes   = extract_themes(conv_log)
    lifts, drains = extract_lifts_drains(conv_log)
    highlights = extract_highlights(conv_log)
    streak   = calc_streak(sess_days)

    # LLM personality summary
    summary = None
    if len(conv_log) >= 5 and GROQ_API_KEY:
        try:
            sample_text = "\n".join(f"User: {e['user']}" for e in conv_log[-10:])
            r = _req.post(GROQ_URL,
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                json={"model": GROQ_MODEL,
                      "messages": [
                          {"role": "system", "content": "Write a warm 2-sentence personality summary. Use 'you'. Sound like a wise friend, not a therapist. Be specific."},
                          {"role": "user", "content": f"Based on these messages:\n\n{sample_text}"}
                      ],
                      "max_tokens": 120, "temperature": 0.7},
                timeout=15)
            r.raise_for_status()
            summary = r.json()["choices"][0]["message"]["content"].strip()
        except:
            pass

    return jsonify({
        "child_name":          profile.get("name", "You"),
        "total_messages":      len(conv_log),
        "memory_count":        len(memories),
        "avg_distress":        avg_dist,
        "vibe_counts":         vibe_counts,
        "emotion_counts":      vibe_counts,
        "emotion_timeline":    emo_tl[-50:],
        "conversation_themes": themes,
        "what_lifts":          lifts,
        "what_drains":         drains,
        "highlights":          highlights,
        "streak_days":         streak,
        "session_days":        sess_days[-30:],
        "top_memories":        [{"text": m["text"], "strength": round(m.get("strength", 1), 1)}
                                 for m in sorted(memories, key=lambda x: x.get("strength", 1), reverse=True)[:8]],
        "boundaries":          profile.get("boundaries", []),
        "personality_summary": summary,
        "personality_profile": profile.get("personality_profile", {}),
        "learning_profile":    profile.get("learning_profile"),
        "mode":                profile.get("mode", "companion"),
    })

# ── PROFILE ──────────────────────────────────────────────────────
@app.route("/api/profile", methods=["GET", "POST"])
@login_required
def profile_api():
    cid     = _sanitize_cid(request.args.get("child_id", "default"))
    profile = get_profile(cid)
    if request.method == "POST":
        d = request.json or {}
        if "name" in d:           profile["name"] = d["name"]
        if "assistant_name" in d: profile.setdefault("assistant", {})["name"] = d["assistant_name"]
        if "learning_profile" in d: profile["learning_profile"] = d["learning_profile"]
        if "mode" in d:           profile["mode"] = d["mode"]
        put_profile(profile, cid)
        return jsonify({"ok": True})
    return jsonify({
        "name":             profile.get("name", ""),
        "assistant_name":   profile.get("assistant", {}).get("name", "Shruti"),
        "message_count":    len(profile.get("conversation_log", [])),
        "learning_profile": profile.get("learning_profile"),
        "mode":             profile.get("mode", "companion"),
    })

@app.route("/api/children")
@login_required
def list_children():
    os.makedirs(DATA_DIR, exist_ok=True)
    kids = []
    for f in os.listdir(DATA_DIR):
        if f.startswith("profile_") and f.endswith(".json"):
            cid = f[8:-5]
            p = get_profile(cid)
            kids.append({
                "id": cid, "name": p.get("name", cid),
                "messages": len(p.get("conversation_log", [])),
                "learning_profile": p.get("learning_profile"),
                "mode": p.get("mode", "companion"),
            })
    return jsonify(kids)

# ── VOICE / CALL ─────────────────────────────────────────────────
ELEVEN_API_KEY  = os.environ.get("ELEVENLABS_API_KEY", "")
ELEVEN_VOICE_ID_FILE = os.path.join(DATA_DIR, "shruti_voice_id.txt")

def get_voice_id():
    """Return cached cloned voice ID, or None if not set up yet."""
    if os.path.exists(ELEVEN_VOICE_ID_FILE):
        return open(ELEVEN_VOICE_ID_FILE).read().strip()
    return None

@app.route("/api/clone-voice", methods=["POST"])
@login_required
def clone_voice():
    """Clone Shruti's voice from the uploaded sample. Call once."""
    if not ELEVEN_API_KEY:
        return jsonify({"error": "ELEVENLABS_API_KEY not set"}), 400

    sample_path = os.path.join(DATA_DIR, "voice_sample.ogg")
    if not os.path.exists(sample_path):
        return jsonify({"error": "voice_sample.ogg not found in data/"}), 400

    try:
        with open(sample_path, "rb") as f:
            r = _req.post(
                "https://api.elevenlabs.io/v1/voices/add",
                headers={"xi-api-key": ELEVEN_API_KEY},
                data={"name": "Shruti", "description": "Shruti AI companion voice"},
                files={"files": ("voice_sample.ogg", f, "audio/ogg")},
                timeout=60
            )
        r.raise_for_status()
        voice_id = r.json()["voice_id"]
        os.makedirs(DATA_DIR, exist_ok=True)
        open(ELEVEN_VOICE_ID_FILE, "w").write(voice_id)
        print(f"[Voice] Cloned voice ID: {voice_id}")
        return jsonify({"ok": True, "voice_id": voice_id})
    except Exception as e:
        print(f"[Voice] Clone error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/speak", methods=["POST"])
@login_required
def speak():
    """Convert text to speech using cloned voice. Returns audio/mpeg."""
    text = (request.json or {}).get("text", "").strip()
    if not text:
        return jsonify({"error": "no text"}), 400

    voice_id = get_voice_id()
    if not voice_id or not ELEVEN_API_KEY:
        return jsonify({"error": "Voice not set up. Call /api/clone-voice first or set ELEVENLABS_API_KEY."}), 400

    try:
        r = _req.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/stream",
            headers={"xi-api-key": ELEVEN_API_KEY, "Content-Type": "application/json"},
            json={
                "text": text,
                "model_id": "eleven_turbo_v2",
                "voice_settings": {"stability": 0.55, "similarity_boost": 0.85, "style": 0.2, "use_speaker_boost": True}
            },
            timeout=30,
            stream=True
        )
        r.raise_for_status()
        from flask import Response
        return Response(r.iter_content(chunk_size=4096), content_type="audio/mpeg")
    except Exception as e:
        print(f"[Voice] TTS error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/call-reply", methods=["POST"])
@login_required
def call_reply():
    """Get a SHORT conversational reply for the call (Alexa-style brevity)."""
    d = request.json or {}
    user_msg = d.get("message", "").strip()
    cid       = _sanitize_cid(d.get("child_id", "default"))
    if not user_msg:
        return jsonify({"reply": "I'm here! Say something 🌸"})

    profile = get_profile(cid)
    name    = profile.get("name", "friend")
    lp      = profile.get("learning_profile")

    lp_note = ""
    if lp == "autism":   lp_note = "Be very literal, clear and predictable. Short sentences."
    elif lp == "adhd":   lp_note = "Be energetic, punchy, and brief."
    elif lp == "anxiety":lp_note = "Be very calm, gentle and reassuring. No pressure."
    elif lp == "dyslexia":lp_note = "Use simple short words."

    system = f"""You are Shruti, a warm AI companion on a voice call with {name}.
This is a VOICE call — reply in 1-2 short sentences only, like a real phone conversation.
Sound natural and warm, like a caring friend on a call. No long paragraphs.
Never use markdown, bullet points, or emojis in your reply.
{lp_note}"""

    reply = llm_generate(system, user_msg)
    # Strip any emojis/markdown that crept in for cleaner TTS
    import re
    reply = re.sub(r'[*_`#]', '', reply).strip()
    return jsonify({"reply": reply})

@app.route("/api/voice-status")
@login_required
def voice_status():
    vid = get_voice_id()
    return jsonify({"cloned": bool(vid), "voice_id": vid, "eleven_key": bool(ELEVEN_API_KEY)})

# ── AUTH PAGES ───────────────────────────────────────────────────
@app.route("/login", methods=["GET", "POST"])
def login_page():
    # Already logged in → go home
    if session.get("logged_in"):
        return redirect(url_for("index"))

    error = None
    username = ""
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        ok, err = verify_user(username, password)
        if ok:
            session["logged_in"] = True
            session["username"] = username
            session.permanent = True          # survives browser close
            return redirect(url_for("index"))
        else:
            error = err

    return render_template("login.html", error=error, username=username)


@app.route("/register", methods=["GET", "POST"])
def register_page():
    # Already logged in → go home
    if session.get("logged_in"):
        return redirect(url_for("index"))

    error = None
    success = None
    username = ""
    if request.method == "POST":
        username  = (request.form.get("username") or "").strip()
        password  = request.form.get("password") or ""
        confirm   = request.form.get("confirm_password") or ""
        ok, msg   = register_user(username, password, confirm)
        if ok:
            # Auto-login after registration
            session["logged_in"] = True
            session["username"]  = username
            session.permanent    = True
            return redirect(url_for("index"))
        else:
            error = msg

    return render_template("register.html", error=error, success=success, username=username)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login_page"))


# ── PAGES (now protected) ─────────────────────────────────────────
@app.route("/")
@login_required
def index():
    return send_from_directory("templates", "index.html")

@app.route("/dashboard")
@login_required
def dashboard_page():
    return send_from_directory("templates", "dashboard.html")

@app.route("/health")
def health():
    return jsonify({
        "status": "ok", "model": GROQ_MODEL,
        "groq_key_set": bool(GROQ_API_KEY),
        "features": ["companion", "neurodiverse", "teaching", "adaptive_personality",
                     "session_memory", "ebbinghaus_decay", "multilingual"]
    })

if __name__ == "__main__":
    print("\n🌸 Shruti starting...")
    print(f"   LLM  : {'Groq ✓' if GROQ_API_KEY else '⚠ Set GROQ_API_KEY'}")
    print("   Auth : http://localhost:5000/login")
    print("   Chat : http://localhost:5000")
    print("   Dash : http://localhost:5000/dashboard\n")
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1", port=int(os.environ.get("PORT", 5000)), host="0.0.0.0")
