"""Turn a transcript into a robot command. Small, predictable rules on purpose:
a person relying on this should always get the same result from the same words."""

from __future__ import annotations

import re
from dataclasses import dataclass

STEP = 10  # degrees per "a bit"
BIG = 30


@dataclass(frozen=True)
class Intent:
    name: str
    arg: int = 0


_PATTERNS: list[tuple[re.Pattern[str], str, int]] = [
    (re.compile(r"\b(stop|freeze|hold it)\b"), "stop", 0),
    (re.compile(r"\b(help|emergency|call (someone|my))\b"), "help", 0),
    (re.compile(r"\b(breathe|breathing|calm me|i'?m (stressed|anxious|panicking))\b"), "breathe", 0),
    (re.compile(r"\b(phone|screen|tablet)\b.*\b(up|higher)\b|\b(up|higher)\b.*\b(phone|screen)\b"), "tilt", +BIG),
    (re.compile(r"\b(phone|screen|tablet)\b.*\b(down|lower)\b|\b(down|lower)\b.*\b(phone|screen)\b"), "tilt", -BIG),
    (re.compile(r"\b(a (little|bit)|slightly) (up|higher)\b"), "tilt", +STEP),
    (re.compile(r"\b(a (little|bit)|slightly) (down|lower)\b"), "tilt", -STEP),
    (re.compile(r"\b(a (little|bit)|slightly) left\b"), "pan", -STEP),
    (re.compile(r"\b(a (little|bit)|slightly) right\b"), "pan", +STEP),
    (re.compile(r"\bleft\b"), "pan", -BIG),
    (re.compile(r"\bright\b"), "pan", +BIG),
    (re.compile(r"\b(look at me|face me|over here)\b"), "face_me", 0),
    (re.compile(r"\b(home|reset|centre|center)\b"), "home", 0),
]


def parse(transcript: str) -> Intent:
    text = transcript.lower().strip()
    for pattern, name, arg in _PATTERNS:
        if pattern.search(text):
            return Intent(name, arg)
    return Intent("chat")
