"""Settings for Calm Companion. Override any value with an environment variable."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass
class Config:
    # Lemonade Server (OpenAI-compatible). Default port for Lemonade is 8000.
    lemonade_url: str = field(default_factory=lambda: _env("LEMONADE_URL", "http://localhost:8000/api/v1"))
    asr_model: str = field(default_factory=lambda: _env("ASR_MODEL", "Whisper-Base"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "Qwen3-1.7B-GGUF"))
    tts_model: str = field(default_factory=lambda: _env("TTS_MODEL", "kokoro-v1"))
    tts_voice: str = field(default_factory=lambda: _env("TTS_VOICE", "af_heart"))

    # Audio capture
    sample_rate: int = 16000
    max_utterance_s: float = 6.0
    silence_s: float = 0.8

    # Arduino UNO R4 WiFi on USB serial. Empty means "no robot attached" (dry run).
    serial_port: str = field(default_factory=lambda: _env("SERIAL_PORT", ""))
    serial_baud: int = 115200

    # Caregiver alert. Uses an ntfy.sh topic by default; leave empty to disable.
    alert_url: str = field(default_factory=lambda: _env("ALERT_URL", ""))

    # Stress: how many calm samples to learn a personal baseline from.
    baseline_samples: int = 5
    # Score (0-1) above which the companion switches to calming mode.
    calm_threshold: float = 0.6
    # Consecutive high-stress utterances before a caregiver alert.
    alert_after: int = 3
