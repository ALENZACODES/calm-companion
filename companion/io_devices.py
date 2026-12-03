"""Hardware edges: microphone, speaker, Arduino serial link and caregiver alert.
Each one degrades gracefully so the app can be tried without the robot attached."""

from __future__ import annotations

import io
import time
import urllib.request
import wave

import numpy as np


class Robot:
    """Sends one command per line to the UNO R4 WiFi. Prints instead when no port is set."""

    def __init__(self, port: str, baud: int):
        self._ser = None
        if port:
            import serial  # pyserial

            self._ser = serial.Serial(port, baud, timeout=1)
            time.sleep(2)  # UNO resets when the port opens

    def send(self, line: str) -> None:
        if self._ser:
            self._ser.write((line + "\n").encode())
        else:
            print(f"[robot] {line}")


def alert_caregiver(url: str, message: str) -> bool:
    if not url:
        print(f"[alert] (no ALERT_URL set) {message}")
        return False
    req = urllib.request.Request(url, data=message.encode(), method="POST", headers={"Title": "Calm Companion"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return 200 <= resp.status < 300
    except OSError as exc:
        print(f"[alert] failed: {exc}")
        return False


def record_utterance(sr: int, max_s: float, silence_s: float, threshold: float = 0.015) -> np.ndarray:
    """Waits for speech, then records until a short silence. Needs the sounddevice package."""
    import sounddevice as sd

    block = int(0.05 * sr)
    chunks: list[np.ndarray] = []
    quiet = 0.0
    started = False
    with sd.InputStream(samplerate=sr, channels=1, dtype="float32", blocksize=block) as stream:
        while True:
            data, _ = stream.read(block)
            data = data[:, 0].copy()
            loud = float(np.sqrt(np.mean(data**2))) > threshold
            if not started:
                if loud:
                    started = True
                    chunks.append(data)
                continue
            chunks.append(data)
            quiet = 0.0 if loud else quiet + 0.05
            if quiet >= silence_s or len(chunks) * 0.05 >= max_s:
                return np.concatenate(chunks)


def play_wav(wav: bytes) -> None:
    try:
        import sounddevice as sd
    except ImportError:
        print("[speaker] sounddevice not installed; skipping audio")
        return
    with wave.open(io.BytesIO(wav)) as w:
        frames = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32767
        sd.play(frames, w.getframerate())
        sd.wait()
