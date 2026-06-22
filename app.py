"""Flask web server for the X Video Transcript tool.

Starts a transcription job in a background thread and streams progress to the
browser with Server-Sent Events, so the transcript appears live as the model
produces each segment.
"""
from __future__ import annotations

import json
import os
import queue
import threading
import uuid

from flask import Flask, Response, jsonify, render_template, request, stream_with_context

import transcriber

app = Flask(__name__)

DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# job_id -> event Queue. Cleaned up when its SSE stream closes.
_jobs: dict[str, "queue.Queue"] = {}


@app.route("/")
def index():
    device, compute = transcriber.detect_device()
    return render_template(
        "index.html",
        models=transcriber.AVAILABLE_MODELS,
        device=device,
        compute=compute,
    )


@app.route("/api/transcribe", methods=["POST"])
def start_job():
    data = request.get_json(force=True, silent=True) or {}
    url = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "Lütfen bir X video bağlantısı girin."}), 400

    model_size = data.get("model") or "base"
    if model_size not in transcriber.AVAILABLE_MODELS:
        model_size = "base"
    language = (data.get("language") or "").strip() or None
    task = "translate" if data.get("task") == "translate" else "transcribe"

    job_id = uuid.uuid4().hex
    q: "queue.Queue" = queue.Queue()
    _jobs[job_id] = q

    def worker():
        transcriber.run_job(url, model_size, language, task, DOWNLOAD_DIR, q.put)
        q.put({"type": "_end"})

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"job_id": job_id})


@app.route("/api/stream/<job_id>")
def stream(job_id: str):
    q = _jobs.get(job_id)
    if q is None:
        return jsonify({"error": "İş bulunamadı veya süresi doldu."}), 404

    @stream_with_context
    def generate():
        try:
            while True:
                event = q.get()
                if event.get("type") == "_end":
                    break
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        finally:
            _jobs.pop(job_id, None)

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    print(f"\n  ▶  X Video Transcript  →  http://127.0.0.1:{port}\n")
    app.run(host="127.0.0.1", port=port, threaded=True, debug=False)
