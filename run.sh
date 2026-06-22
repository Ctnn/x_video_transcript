#!/usr/bin/env bash
# Launch the X Video Transcript web app.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d "venv" ]; then
  echo "▶  İlk kurulum: sanal ortam oluşturuluyor…"
  python3 -m venv venv
  ./venv/bin/pip install --upgrade pip -q
  ./venv/bin/pip install -r requirements.txt
fi

# ffmpeg is required by yt-dlp for audio extraction.
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "⚠  ffmpeg bulunamadı. Kurmak için: sudo apt install ffmpeg" >&2
fi

PORT="${PORT:-5000}"
URL="http://127.0.0.1:${PORT}"

# Open the browser shortly after the server starts (best-effort).
( sleep 1.5; command -v xdg-open >/dev/null 2>&1 && xdg-open "$URL" >/dev/null 2>&1 || true ) &

PORT="$PORT" exec ./venv/bin/python app.py
