"""Run Calm Companion:  python -m companion

1. Start Lemonade Server and load the three models (see README).
2. Optionally plug in the UNO R4 WiFi and set SERIAL_PORT.
3. Speak. The first few sentences teach it your calm voice.
"""

from __future__ import annotations

import sys

from .brain import Brain
from .config import Config
from .io_devices import Robot, alert_caregiver, play_wav, record_utterance
from .lemonade_client import LemonadeClient
from .stress import StressMeter, extract


def main() -> int:
    cfg = Config()
    lemon = LemonadeClient(cfg.lemonade_url)
    if not lemon.health():
        print(f"Lemonade Server is not reachable at {cfg.lemonade_url}. Start it with: lemonade-server serve")
        return 1

    robot = Robot(cfg.serial_port, cfg.serial_baud)
    meter = StressMeter(cfg.baseline_samples)
    brain = Brain(cfg)
    robot.send("HOME")
    robot.send("FACE happy")
    print("Calm Companion is listening. Say a few calm sentences first so it learns your voice. Ctrl+C to quit.")

    try:
        while True:
            audio = record_utterance(cfg.sample_rate, cfg.max_utterance_s, cfg.silence_s)
            robot.send("FACE listen")
            heard = lemon.transcribe(audio, cfg.sample_rate, cfg.asr_model)
            text = str(heard.value)
            if not text:
                continue
            feats = extract(audio, cfg.sample_rate, text)
            if not meter.calibrated:
                meter.add_baseline(feats)
                print(f"[baseline {len(meter._samples)}/{cfg.baseline_samples}] {text}")
            stress = meter.score(feats, text)
            print(f"you: {text}   (stress {stress.score:.2f} {stress.reasons}; asr {heard.seconds:.2f}s)")

            act = brain.decide(text, stress)
            for line in act.commands:
                robot.send(line)
            if act.alert:
                alert_caregiver(cfg.alert_url, f'Calm Companion: the person may need help. They said: "{text}"')
            say = act.say
            if act.ask_llm:
                reply = lemon.chat(brain.llm_messages(text, stress), cfg.llm_model)
                say = brain.remember_reply(str(reply.value))
                print(f"     (llm {reply.seconds:.2f}s)")
            if say:
                print(f"companion: {say}")
                spoken = lemon.speak(say, cfg.tts_model, cfg.tts_voice)
                play_wav(spoken.value)  # type: ignore[arg-type]
    except KeyboardInterrupt:
        robot.send("HOME")
        robot.send("FACE calm")
        return 0


if __name__ == "__main__":
    sys.exit(main())
