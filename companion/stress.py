"""Voice stress estimate from simple, explainable features.

This is not a medical or diagnostic tool. It compares each utterance with the
person's own calm baseline and returns a score from 0 (calm) to 1 (stressed),
plus the reasons, so the companion can say why it reacted.

Features (all computed locally with NumPy):
- loudness: RMS level in dBFS
- pitch: median fundamental frequency (autocorrelation) and its variability
- pace: words per second, when a transcript is available
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

DISTRESS_WORDS = ("help", "pain", "hurts", "can't breathe", "scared", "emergency", "fell", "stuck")


@dataclass
class Features:
    loudness_db: float
    pitch_hz: float
    pitch_var: float
    words_per_s: float

    def as_vector(self) -> np.ndarray:
        return np.array([self.loudness_db, self.pitch_hz, self.pitch_var, self.words_per_s], dtype=float)


def rms_db(audio: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(audio)))) if audio.size else 0.0
    return 20.0 * math.log10(max(rms, 1e-9))


def frame_pitch(frame: np.ndarray, sr: int, fmin: float = 70.0, fmax: float = 400.0) -> float:
    """Autocorrelation pitch for one frame. Returns 0.0 when unvoiced."""
    frame = frame - frame.mean()
    if np.max(np.abs(frame)) < 1e-3:
        return 0.0
    corr = np.correlate(frame, frame, mode="full")[len(frame) - 1 :]
    lo, hi = int(sr / fmax), int(sr / fmin)
    if hi >= len(corr):
        return 0.0
    lag = lo + int(np.argmax(corr[lo:hi]))
    if corr[0] <= 0 or corr[lag] / corr[0] < 0.3:
        return 0.0
    return sr / lag


def extract(audio: np.ndarray, sr: int, transcript: str = "") -> Features:
    audio = np.asarray(audio, dtype=float)
    frame_len = int(0.04 * sr)
    hop = frame_len // 2
    pitches = [
        p
        for i in range(0, max(len(audio) - frame_len, 0), hop)
        if (p := frame_pitch(audio[i : i + frame_len], sr)) > 0
    ]
    pitch = float(np.median(pitches)) if pitches else 0.0
    pitch_var = float(np.std(pitches)) if len(pitches) > 1 else 0.0
    duration = len(audio) / sr if sr else 0.0
    words = len(transcript.split())
    wps = words / duration if duration > 0 else 0.0
    return Features(rms_db(audio), pitch, pitch_var, wps)


@dataclass
class StressResult:
    score: float
    reasons: list[str] = field(default_factory=list)
    distress_words: list[str] = field(default_factory=list)


class StressMeter:
    """Learns a calm baseline, then scores new utterances against it."""

    NAMES = ("louder", "higher pitch", "shakier pitch", "faster speech")
    # Minimum spread per feature so a very steady baseline does not make tiny changes look huge.
    MIN_STD = np.array([3.0, 15.0, 8.0, 0.4])

    def __init__(self, baseline_samples: int = 5):
        self.baseline_samples = baseline_samples
        self._samples: list[np.ndarray] = []

    @property
    def calibrated(self) -> bool:
        return len(self._samples) >= self.baseline_samples

    def add_baseline(self, feats: Features) -> None:
        self._samples.append(feats.as_vector())

    def score(self, feats: Features, transcript: str = "") -> StressResult:
        text = transcript.lower()
        hits = [w for w in DISTRESS_WORDS if w in text]
        if not self.calibrated:
            # Without a baseline, only explicit words count.
            return StressResult(0.9 if hits else 0.0, ["said: " + ", ".join(hits)] if hits else [], hits)

        base = np.vstack(self._samples)
        mean = base.mean(axis=0)
        std = np.maximum(base.std(axis=0), self.MIN_STD)
        z = (feats.as_vector() - mean) / std
        # Only rises count as stress signals; a quiet, slow voice is not scored up.
        rises = np.clip(z, 0, None)
        weights = np.array([0.35, 0.25, 0.2, 0.2])
        raw = float(np.dot(weights, rises))
        score = 1.0 / (1.0 + math.exp(-2.0 * (raw - 1.0)))
        reasons = [self.NAMES[i] for i in np.argsort(-rises) if rises[i] >= 1.0]
        if hits:
            score = max(score, 0.9)
            reasons.insert(0, "said: " + ", ".join(hits))
        return StressResult(round(score, 3), reasons, hits)
