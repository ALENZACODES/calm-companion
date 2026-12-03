"""Decides what the companion does for each utterance: robot commands, face,
spoken reply and whether to alert a caregiver."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .config import Config
from .intents import Intent, parse
from .stress import StressResult

SYSTEM_PROMPT = (
    "You are Calm Companion, a gentle desk helper for a person with limited hand mobility. "
    "Reply in one or two short, plain sentences. Be warm and steady. Never give medical advice; "
    "if something sounds urgent, say you are letting their contact know. "
    "If the person seems stressed, acknowledge it and offer a slow breath together."
)

FIXED_REPLIES = {
    "stop": "Stopping now.",
    "help": "I'm letting your contact know right now. I'm here with you.",
    "breathe": "Let's breathe together. In as the light grows, out as it fades.",
    "tilt": "Moving the phone.",
    "pan": "Turning the phone.",
    "face_me": "I'm looking at you.",
    "home": "Back to the start position.",
}


@dataclass
class Action:
    commands: list[str] = field(default_factory=list)  # serial lines for the Arduino
    say: str = ""
    alert: bool = False
    ask_llm: bool = False


class Brain:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.high_streak = 0
        self.history: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]

    def decide(self, transcript: str, stress: StressResult) -> Action:
        intent: Intent = parse(transcript)
        act = Action()
        stressed = stress.score >= self.cfg.calm_threshold
        self.high_streak = self.high_streak + 1 if stressed else 0

        # Face first, so the person sees a reaction straight away.
        act.commands.append("FACE " + ("concern" if stressed else "listen"))

        if intent.name == "stop":
            act.commands = ["STOP", "FACE calm"]
        elif intent.name == "help":
            act.commands += ["FACE concern", "NOD"]
            act.alert = True
        elif intent.name == "breathe":
            act.commands.append("BREATHE 4")
        elif intent.name == "tilt":
            act.commands += [f"TILT {intent.arg:+d}", "NOD"]
        elif intent.name == "pan":
            act.commands += [f"PAN {intent.arg:+d}", "NOD"]
        elif intent.name == "face_me":
            act.commands.append("LOOK center")
        elif intent.name == "home":
            act.commands.append("HOME")
        else:
            act.ask_llm = True

        if intent.name in FIXED_REPLIES:
            act.say = FIXED_REPLIES[intent.name]

        if stressed and intent.name not in ("stop", "help", "breathe"):
            act.commands.append("BREATHE 3")
        if self.high_streak >= self.cfg.alert_after:
            act.alert = True
            self.high_streak = 0
        if not stressed and intent.name not in ("stop", "help"):
            act.commands.append("FACE happy")
        return act

    def llm_messages(self, transcript: str, stress: StressResult) -> list[dict]:
        note = ""
        if stress.score >= self.cfg.calm_threshold:
            note = f" [The person sounds stressed: {', '.join(stress.reasons) or 'tone'}.]"
        self.history.append({"role": "user", "content": transcript + note})
        # Keep the context short so small local models stay fast.
        return [self.history[0]] + self.history[-6:]

    def remember_reply(self, reply: str) -> str:
        reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.S).strip()
        self.history.append({"role": "assistant", "content": reply})
        return reply
