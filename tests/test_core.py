import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np

from companion.brain import Brain
from companion.config import Config
from companion.intents import parse
from companion.lemonade_client import LemonadeClient
from companion.stress import StressMeter, extract, frame_pitch

SR = 16000


def tone(freq, amp, seconds=1.5):
    t = np.arange(int(SR * seconds)) / SR
    rng = np.random.default_rng(int(freq))
    return amp * np.sin(2 * np.pi * freq * t) + 0.002 * rng.standard_normal(t.size)


def test_pitch_estimate():
    assert abs(frame_pitch(tone(150, 0.3)[:640], SR) - 150) < 8


def test_calm_voice_scores_low_and_stressed_voice_scores_high():
    meter = StressMeter(baseline_samples=3)
    for f in (118, 122, 120):
        meter.add_baseline(extract(tone(f, 0.05), SR, "please move the phone a bit"))
    calm = meter.score(extract(tone(121, 0.05), SR, "thank you that is good"))
    stressed = meter.score(extract(tone(230, 0.4), SR, "no no no move it now move it now please now"))
    assert calm.score < 0.3
    assert stressed.score > 0.7
    assert "louder" in stressed.reasons


def test_distress_words_override():
    meter = StressMeter(baseline_samples=1)
    meter.add_baseline(extract(tone(120, 0.05), SR, "hello"))
    res = meter.score(extract(tone(120, 0.05), SR, "help I fell"), "help I fell")
    assert res.score >= 0.9 and "help" in res.distress_words


def test_intents():
    assert parse("phone up please").name == "tilt" and parse("phone up please").arg > 0
    assert parse("a bit left").arg == -10
    assert parse("STOP").name == "stop"
    assert parse("help me").name == "help"
    assert parse("what's the weather like").name == "chat"


def test_brain_alerts_on_help_and_streak():
    cfg = Config()
    brain = Brain(cfg)
    from companion.stress import StressResult

    assert brain.decide("help", StressResult(0.95)).alert
    brain = Brain(cfg)
    high = StressResult(0.8, ["louder"])
    alerts = [brain.decide("tell me something", high).alert for _ in range(cfg.alert_after)]
    assert alerts[-1] and not any(alerts[:-1])


class FakeLemonade(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[]}')

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        if self.path.endswith("/audio/transcriptions"):
            assert b"RIFF" in body and b'name="model"' in body
            self.wfile.write(json.dumps({"text": " phone up "}).encode())
        elif self.path.endswith("/chat/completions"):
            req = json.loads(body)
            assert req["messages"][0]["role"] == "system"
            self.wfile.write(json.dumps({"choices": [{"message": {"content": "<think>x</think>Here."}}]}).encode())
        elif self.path.endswith("/audio/speech"):
            self.wfile.write(b"RIFFfakewav")


def test_client_round_trip():
    server = HTTPServer(("127.0.0.1", 0), FakeLemonade)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    client = LemonadeClient(f"http://127.0.0.1:{server.server_port}/api/v1")
    try:
        assert client.health()
        assert client.transcribe(tone(120, 0.1, 0.5), SR, "Whisper-Base").value == "phone up"
        brain = Brain(Config())
        reply = client.chat([{"role": "system", "content": "x"}, {"role": "user", "content": "hi"}], "m")
        assert brain.remember_reply(reply.value) == "Here."
        assert client.speak("hi", "kokoro-v1", "af_heart").value.startswith(b"RIFF")
    finally:
        server.shutdown()
