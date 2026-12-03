# Calm Companion

A hands-free, stress-aware desk helper for people with limited hand mobility, such as people living with spinal cord injury. It listens for short voice commands, notices when your voice sounds stressed, and responds with an LED face, a guided breathing pattern and gentle motion. It also moves your phone into view when you ask, and alerts a caregiver when you say "help".

Everything runs **locally** on [Lemonade](https://lemonade-server.ai), AMD's open local-AI server. No audio leaves the computer.

![Calm Companion](https://alenza.dev/assets/calm-companion.jpg)

Build log and parts: [Hackster project](https://www.hackster.io/johnnykhan1/calm-companion-hands-free-stress-aware-helper-eb77bc)

## How it works

```
 microphone ─► Lemonade /audio/transcriptions (whisper.cpp) ─► text
                       │
   voice features ─────┴─► stress score vs. your own calm baseline
                                 │
            rules for commands ──┴─► Lemonade /chat/completions (small LLM) for everything else
                                 │
     Arduino UNO R4 WiFi ◄── serial: FACE / BREATHE / PAN / TILT / NOD / HOME / STOP
     speaker            ◄── Lemonade /audio/speech (Kokoro)
     caregiver phone    ◄── alert (ntfy or any webhook) on "help" or sustained stress
```

| Part | What it does |
|---|---|
| `companion/stress.py` | Loudness, pitch and pace compared with your calm baseline, plus distress words. Returns a 0–1 score **and the reasons**. |
| `companion/intents.py` | Fixed rules for commands ("phone up", "a bit left", "stop", "help"), so the same words always do the same thing. |
| `companion/brain.py` | Picks the face, motion, reply and whether to alert. |
| `companion/lemonade_client.py` | Standard-library client for Lemonade's OpenAI-compatible API. |
| `firmware/calm_companion/` | UNO R4 WiFi sketch: LED-matrix faces, breathing animation, eased servo motion and a hardware stop button. |
| `benchmarks/bench.py` | Measures speech-to-text, LLM and text-to-speech latency on your machine. |

## Run it

1. Install Lemonade Server from https://lemonade-server.ai and start it:
   ```
   lemonade-server serve
   lemonade-server pull Whisper-Base
   lemonade-server pull Qwen3-1.7B-GGUF
   lemonade-server pull kokoro-v1
   ```
   On a Ryzen AI laptop, speech-to-text and the LLM can run on the NPU; the defaults also work on any CPU or GPU.
2. Install the Python side:
   ```
   pip install -r requirements.txt
   ```
3. Optional: flash `firmware/calm_companion/calm_companion.ino` to an Arduino UNO R4 WiFi, then set `SERIAL_PORT` (for example `COM4` or `/dev/ttyACM0`).
4. Optional: set `ALERT_URL` to an ntfy topic such as `https://ntfy.sh/your-private-topic` and install the ntfy app on the caregiver's phone.
5. Start it:
   ```
   python -m companion
   ```
   Say a few calm sentences first: the companion learns *your* normal voice before it judges stress.

Without the Arduino attached, robot commands are printed instead, so you can try the whole loop on a laptop.

## Benchmarks

```
python benchmarks/bench.py --runs 10 --wav my_sentence_16k.wav
```
Writes `benchmarks/results.md` with median and p90 latency for each stage and for the full loop.

## Tests

```
pip install pytest && python -m pytest -q
```
The tests cover the stress score, command rules, alert logic and the Lemonade client against a fake server.

## Limits, honestly

- The stress score is a simple signal for comfort features. It is **not** a medical or diagnostic tool.
- The robot has not yet been tested with users; testing with people with lived experience is the next step.
- Command words are English only for now.

## License

MIT. Built by [ALENZA CODES](https://alenza.dev) for the AMD Lemonade Developer Challenge and the Hackster Emotion in Motion contest.
