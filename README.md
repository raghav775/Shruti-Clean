# श्रुति · Shruti v3 — Offline AI Companion for Neurodiverse Children

> "To listen." — The only principle that drives every design decision.

## Quick Start

```bash
# 1. Set your Anthropic API key (free tier works)
export ANTHROPIC_API_KEY=sk-ant-...

# 2. Install and run
pip install -r requirements.txt
python server.py

# 3. Open browser
# Chat:      http://localhost:5000
# Dashboard: http://localhost:5000/dashboard
```

## What Shruti Does

Shruti is a fully private AI companion designed for neurodiverse children —
kids with autism, dyslexia, ADHD — especially in environments with no internet:
army hospitals, rural schools, conflict zones.

### Core Features
- 🧠 **Ebbinghaus Memory Engine** — R(t) = e^(-t/S), half-life 45 days, no vector DB
- 🔒 **AES-256-GCM Encryption** — All profiles encrypted locally. Zero cloud calls.
- 🌐 **Multilingual** — English, Hindi, Hinglish. Auto-detected per message.
- 🎭 **Emotion Tracking** — Distress detection, reaction learning, adapts over time
- 📊 **Caregiver Dashboard** — Session history, emotion timeline, memory strength
- 🎤 **Voice Input** — Web Speech API (browser-native, no API cost)
- 👨‍👩‍👧 **Multi-profile** — One device, multiple children

### Architecture
```
Input → Language Detection → Distress Analysis → Response Planning
     → Ebbinghaus Memory Lookup → Claude LLM → Truth Filter
     → Mirror-Guide Wrapper → AES-256-GCM Save
```

## Privacy Promise
- Zero API calls for data storage
- Zero telemetry
- Zero behavioral data harvested
- User controls /remember /forget /delete all
- Kids own their data

## CLI Commands (chat)
```
/reflect          — Evening reflection (2 questions)
/remember         — View all memories
/remember <text>  — Save a memory
/forget last      — Delete last memory
/delete all       — Wipe everything
/boundary add <x> — Set a topic boundary
/privacy          — View privacy info
/help             — All commands
```

## Tech Stack
- **LLM**: Claude Sonnet (Anthropic API) — Ollama phi3:mini fallback
- **Backend**: Flask + Python 3.x
- **Memory**: Custom Ebbinghaus curve, pure Python math
- **Encryption**: AES-256-GCM + PBKDF2-HMAC-SHA256 (310,000 iterations)
- **Frontend**: Vanilla HTML/CSS/JS (zero framework, loads instantly)
- **Voice**: Web Speech API (browser-native)

## Roadmap
- [ ] Offline Whisper voice (tiny model)
- [ ] Raspberry Pi deployment (₹2000 hardware)
- [ ] Android app (quantised model, 4GB RAM)
- [ ] AIIMS / IIT Delhi clinical pilot
- [ ] Regional languages: Tamil, Bengali, Marathi

---
Built by Raghav Gulati · VIPS New Delhi · rg.raghavgulati@gmail.com
Winner — Reskill × Satakunta University International Ideathon, Finland [2022]
