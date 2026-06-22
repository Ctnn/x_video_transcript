#!/usr/bin/env python3
"""Headless command-line interface for transcribing an X video.

Examples
--------
    ./venv/bin/python cli.py "https://x.com/user/status/123"
    ./venv/bin/python cli.py URL --model large-v3 --lang tr --format srt -o out.srt
"""
from __future__ import annotations

import argparse
import os
import sys

import transcriber

DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")


def main() -> int:
    p = argparse.ArgumentParser(description="X (Twitter) videolarını metne dönüştürür.")
    p.add_argument("url", help="X video / gönderi bağlantısı")
    p.add_argument("--model", default="base", choices=transcriber.AVAILABLE_MODELS)
    p.add_argument("--lang", default=None, help="Dil kodu (örn. tr, en). Boşsa otomatik.")
    p.add_argument("--task", default="transcribe", choices=["transcribe", "translate"])
    p.add_argument("--format", default="txt", choices=["txt", "srt", "vtt"])
    p.add_argument("-o", "--output", help="Çıktı dosyası (verilmezse ekrana yazar)")
    args = p.parse_args()

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    result: dict = {}

    def on_event(ev: dict) -> None:
        t = ev["type"]
        if t == "status":
            print(f"  • {ev['message']}", file=sys.stderr)
        elif t == "model":
            print(f"  • Donanım: {ev['device'].upper()} ({ev['compute_type']})", file=sys.stderr)
        elif t == "language":
            print(f"  • Dil: {ev['language']} (%{ev['probability'] * 100:.0f})", file=sys.stderr)
        elif t == "segment":
            print(f"\r  • Transkript: %{ev['progress']:.0f}", end="", file=sys.stderr)
        elif t == "done":
            print(f"\r  • Bitti: {ev['segment_count']} segment, {ev['elapsed']}s", file=sys.stderr)
            result.update(ev)
        elif t == "error":
            print(f"\n  ✗ Hata: {ev['message']}", file=sys.stderr)

    transcriber.run_job(args.url, args.model, args.lang, args.task, DOWNLOAD_DIR, on_event)

    if not result:
        return 1

    segments = result["segments"]
    if args.format == "srt":
        text = transcriber.to_srt(segments)
    elif args.format == "vtt":
        text = transcriber.to_vtt(segments)
    else:
        text = result["full_text"]

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"  → Kaydedildi: {args.output}", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
