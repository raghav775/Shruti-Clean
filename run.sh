#!/bin/bash
echo ""
echo "🌸 Shruti — starting up..."
echo ""
pip install -r requirements.txt -q

if [ -z "$GROQ_API_KEY" ]; then
  echo "⚠️  No GROQ_API_KEY found!"
  echo "   Get your free key at: https://console.groq.com"
  echo "   Then run: export GROQ_API_KEY=gsk_..."
  echo ""
  echo "   (Will fall back to Ollama if running locally)"
else
  echo "✅ Groq key found — unlimited free tier active"
fi

echo ""
echo "   Chat:      http://localhost:5000"
echo "   Dashboard: http://localhost:5000/dashboard"
echo ""
python server.py
