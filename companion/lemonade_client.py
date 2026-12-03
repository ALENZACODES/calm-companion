"""Minimal client for Lemonade Server's OpenAI-compatible API.

Uses three endpoints, all running locally:
  POST /audio/transcriptions   speech -> text   (whisper.cpp; NPU, GPU or CPU)
  POST /chat/completions       text -> calm reply (llama.cpp / Ryzen AI NPU)
  POST /audio/speech           text -> voice     (Kokoro)
Only the standard library is needed, so the client runs anywhere.
"""

from __future__ import annotations

import io
import json
import time
import urllib.request
import uuid
import wave
from dataclasses import dataclass

import numpy as np


@dataclass
class Timed:
    value: object
    seconds: float


def wav_bytes(audio: np.ndarray, sr: int) -> bytes:
    pcm = np.clip(np.asarray(audio, dtype=float), -1.0, 1.0)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((pcm * 32767).astype("<i2").tobytes())
    return buf.getvalue()


class LemonadeClient:
    def __init__(self, base_url: str, timeout: float = 60.0):
        self.base = base_url.rstrip("/")
        self.timeout = timeout

    # -- low level -------------------------------------------------------
    def _post(self, path: str, body: bytes, content_type: str) -> bytes:
        req = urllib.request.Request(
            self.base + path, data=body, method="POST", headers={"Content-Type": content_type}
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return resp.read()

    def _post_json(self, path: str, payload: dict) -> bytes:
        return self._post(path, json.dumps(payload).encode(), "application/json")

    # -- endpoints -------------------------------------------------------
    def health(self) -> bool:
        try:
            with urllib.request.urlopen(self.base + "/models", timeout=5) as resp:
                return resp.status == 200
        except OSError:
            return False

    def transcribe(self, audio: np.ndarray, sr: int, model: str) -> Timed:
        boundary = uuid.uuid4().hex
        parts = [
            f'--{boundary}\r\nContent-Disposition: form-data; name="model"\r\n\r\n{model}\r\n'.encode(),
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="speech.wav"\r\n'
                "Content-Type: audio/wav\r\n\r\n"
            ).encode()
            + wav_bytes(audio, sr)
            + b"\r\n",
            f"--{boundary}--\r\n".encode(),
        ]
        t0 = time.perf_counter()
        raw = self._post("/audio/transcriptions", b"".join(parts), f"multipart/form-data; boundary={boundary}")
        text = json.loads(raw).get("text", "").strip()
        return Timed(text, time.perf_counter() - t0)

    def chat(self, messages: list[dict], model: str, max_tokens: int = 80) -> Timed:
        t0 = time.perf_counter()
        raw = self._post_json(
            "/chat/completions",
            {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": 0.4},
        )
        reply = json.loads(raw)["choices"][0]["message"]["content"].strip()
        return Timed(reply, time.perf_counter() - t0)

    def speak(self, text: str, model: str, voice: str) -> Timed:
        t0 = time.perf_counter()
        audio = self._post_json(
            "/audio/speech", {"model": model, "input": text, "voice": voice, "response_format": "wav"}
        )
        return Timed(audio, time.perf_counter() - t0)
