"""Measure how fast each Lemonade stage is on this machine and write a Markdown table.

    python benchmarks/bench.py --runs 10 --asr Whisper-Base --llm Qwen3-1.7B-GGUF

The companion only feels helpful if the whole loop (hear -> think -> speak) stays
under about two seconds, so this reports the median and 90th percentile per stage.
"""

from __future__ import annotations

import argparse
import platform
import statistics
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from companion.lemonade_client import LemonadeClient  # noqa: E402

SR = 16000


def sample_speech(seconds: float = 3.0) -> np.ndarray:
    """A voiced test signal; for real numbers pass --wav with a recorded sentence."""
    t = np.arange(int(SR * seconds)) / SR
    return 0.1 * np.sin(2 * np.pi * 140 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 3 * t))


def load_wav(path: str) -> np.ndarray:
    import wave

    with wave.open(path) as w:
        assert w.getframerate() == SR, "use a 16 kHz mono WAV"
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float) / 32767


def pct(values: list[float], p: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, int(round(p * (len(s) - 1))))]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000/api/v1")
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--asr", default="Whisper-Base")
    ap.add_argument("--llm", default="Qwen3-1.7B-GGUF")
    ap.add_argument("--tts", default="kokoro-v1")
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--wav", default="")
    ap.add_argument("--out", default="benchmarks/results.md")
    args = ap.parse_args()

    c = LemonadeClient(args.url)
    audio = load_wav(args.wav) if args.wav else sample_speech()
    msgs = [
        {"role": "system", "content": "Reply in one short, calm sentence."},
        {"role": "user", "content": "I'm feeling a bit overwhelmed right now."},
    ]
    stages = {"Speech to text": [], "Calm reply (LLM)": [], "Text to speech": [], "Full loop": []}
    # Warm-up loads each model once so the first run is not counted.
    c.transcribe(audio, SR, args.asr), c.chat(msgs, args.llm), c.speak("Hello.", args.tts, args.voice)
    for _ in range(args.runs):
        a = c.transcribe(audio, SR, args.asr).seconds
        b = c.chat(msgs, args.llm).seconds
        d = c.speak("Let's take a slow breath together.", args.tts, args.voice).seconds
        for k, v in zip(stages, (a, b, d, a + b + d)):
            v and stages[k].append(v)

    lines = [
        f"# Calm Companion on Lemonade: latency ({platform.platform()})",
        "",
        f"Models: ASR `{args.asr}`, LLM `{args.llm}`, TTS `{args.tts}`. Runs: {args.runs}.",
        "",
        "| Stage | Median (s) | p90 (s) |",
        "|---|---|---|",
    ]
    for k, v in stages.items():
        lines.append(f"| {k} | {statistics.median(v):.2f} | {pct(v, 0.9):.2f} |")
    Path(args.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
