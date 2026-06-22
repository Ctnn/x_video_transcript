"""Core logic: download audio from an X (Twitter) video and transcribe it.

The module exposes a callback-driven :func:`run_job` so a web layer can stream
progress events to the browser in real time, plus small subtitle formatters
(:func:`to_srt`, :func:`to_vtt`) reused by the optional CLI.
"""
from __future__ import annotations

import glob
import os
import threading
import time
from typing import Callable, Optional

# Models are expensive to load, so keep one instance per configuration alive
# for the lifetime of the process.
_model_cache: dict = {}
_model_lock = threading.Lock()

Event = dict
OnEvent = Callable[[Event], None]

AVAILABLE_MODELS = ["tiny", "base", "small", "medium", "large-v3"]


# --------------------------------------------------------------------------- #
# Device / model handling
# --------------------------------------------------------------------------- #
def detect_device() -> tuple[str, str]:
    """Return ``(device, compute_type)``, preferring CUDA when available."""
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda", "float16"
    except Exception:
        pass
    return "cpu", "int8"


def _get_model(model_size: str, device: str, compute_type: str):
    key = f"{model_size}|{device}|{compute_type}"
    with _model_lock:
        model = _model_cache.get(key)
        if model is None:
            from faster_whisper import WhisperModel

            model = WhisperModel(model_size, device=device, compute_type=compute_type)
            _model_cache[key] = model
        return model


def load_model(model_size: str, on_event: OnEvent):
    """Load a model, transparently falling back to CPU if GPU init fails."""
    device, compute_type = detect_device()
    try:
        return _get_model(model_size, device, compute_type), device, compute_type
    except Exception:
        if device == "cuda":
            on_event(
                {
                    "type": "status",
                    "phase": "loading_model",
                    "message": "GPU başlatılamadı, CPU'ya geçiliyor…",
                }
            )
            device, compute_type = "cpu", "int8"
            return _get_model(model_size, device, compute_type), device, compute_type
        raise


# --------------------------------------------------------------------------- #
# Download
# --------------------------------------------------------------------------- #
def download_audio(url: str, download_dir: str, on_event: OnEvent):
    """Download the best audio track of an X video and return ``(path, info)``."""
    import yt_dlp

    def progress_hook(d: dict) -> None:
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            if total:
                on_event(
                    {
                        "type": "download_progress",
                        "percent": round(downloaded / total * 100, 1),
                    }
                )
        elif d.get("status") == "finished":
            on_event({"type": "download_progress", "percent": 100.0})

    # First pass: metadata only (fast) so the UI can render the video card.
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True}) as ydl:
        info = ydl.extract_info(url, download=False)

    if info.get("entries"):  # a thread/playlist -> take the first playable item
        entries = [e for e in info["entries"] if e]
        if not entries:
            raise RuntimeError("Bu bağlantıda indirilebilir bir video bulunamadı.")
        info = entries[0]

    on_event(
        {
            "type": "metadata",
            "title": info.get("title") or "X Video",
            "uploader": info.get("uploader") or info.get("uploader_id") or "",
            "duration": info.get("duration"),
            "thumbnail": info.get("thumbnail"),
            "webpage_url": info.get("webpage_url") or url,
        }
    )

    vid = info.get("id", "audio")
    dl_opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(download_dir, vid + ".%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "progress_hooks": [progress_hook],
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "0"}
        ],
    }
    with yt_dlp.YoutubeDL(dl_opts) as ydl:
        ydl.download([url])

    audio_path = os.path.join(download_dir, vid + ".mp3")
    if not os.path.exists(audio_path):
        candidates = glob.glob(os.path.join(download_dir, vid + ".*"))
        if not candidates:
            raise RuntimeError("Ses dosyası indirilemedi.")
        audio_path = candidates[0]
    return audio_path, info


# --------------------------------------------------------------------------- #
# Transcription
# --------------------------------------------------------------------------- #
def transcribe_audio(model, audio_path: str, language: Optional[str], task: str, on_event: OnEvent):
    segments_gen, info = model.transcribe(
        audio_path,
        language=language or None,
        task=task,
        beam_size=5,
        vad_filter=True,
    )
    on_event(
        {
            "type": "language",
            "language": info.language,
            "probability": round(info.language_probability, 3),
            "duration": round(info.duration, 1),
        }
    )

    total = info.duration or 0
    segments = []
    for seg in segments_gen:
        item = {
            "id": seg.id,
            "start": round(seg.start, 2),
            "end": round(seg.end, 2),
            "text": seg.text.strip(),
        }
        segments.append(item)
        progress = min(99.0, seg.end / total * 100) if total else 0.0
        on_event({"type": "segment", **item, "progress": round(progress, 1)})
    return segments, info


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #
def run_job(
    url: str,
    model_size: str,
    language: Optional[str],
    task: str,
    download_dir: str,
    on_event: OnEvent,
) -> None:
    """Run the full pipeline, emitting events; never raises."""
    start = time.time()
    audio_path = None
    try:
        on_event({"type": "status", "phase": "fetching_info", "message": "Video bilgileri alınıyor…"})
        audio_path, info = download_audio(url, download_dir, on_event)

        on_event(
            {"type": "status", "phase": "loading_model", "message": f"Model yükleniyor ({model_size})…"}
        )
        model, device, compute_type = load_model(model_size, on_event)
        on_event(
            {"type": "model", "device": device, "compute_type": compute_type, "model_size": model_size}
        )

        on_event({"type": "status", "phase": "transcribing", "message": "Transkript oluşturuluyor…"})
        segments, tinfo = transcribe_audio(model, audio_path, language, task, on_event)

        on_event(
            {
                "type": "done",
                "full_text": " ".join(s["text"] for s in segments).strip(),
                "segments": segments,
                "language": tinfo.language,
                "duration": round(tinfo.duration, 1),
                "elapsed": round(time.time() - start, 1),
                "segment_count": len(segments),
                "title": info.get("title") or "X Video",
                "uploader": info.get("uploader") or info.get("uploader_id") or "",
            }
        )
    except Exception as exc:  # surfaced to the browser as a clean error toast
        on_event({"type": "error", "message": str(exc)})
    finally:
        if audio_path and os.path.exists(audio_path):
            try:
                os.remove(audio_path)
            except OSError:
                pass


# --------------------------------------------------------------------------- #
# Subtitle formatters
# --------------------------------------------------------------------------- #
def _fmt_ts(seconds: float, srt: bool = True) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    sep = "," if srt else "."
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def to_srt(segments: list[dict]) -> str:
    out = []
    for i, s in enumerate(segments, 1):
        out += [str(i), f"{_fmt_ts(s['start'])} --> {_fmt_ts(s['end'])}", s["text"], ""]
    return "\n".join(out)


def to_vtt(segments: list[dict]) -> str:
    out = ["WEBVTT", ""]
    for s in segments:
        out += [f"{_fmt_ts(s['start'], False)} --> {_fmt_ts(s['end'], False)}", s["text"], ""]
    return "\n".join(out)
