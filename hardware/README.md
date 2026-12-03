# Calm Companion shield (UNO R4 WiFi)

A 2-layer, all through-hole shield that plugs on top of the Arduino UNO R4 WiFi and gives every part of the robot a labelled connector. Generated with `build_board.py` (KiCad 7 Python API).

| Ref | Connector | Pins | Arduino |
|---|---|---|---|
| J1 | Screw terminal | SERVO 5V in, GND | separate 5 V / 3 A supply for servos |
| J2 / J3 / J4 | Servo headers | GND, V+, signal | D9 head, D10 pan, D11 tilt |
| J5 | PCA9685 servo driver | GND, VCC, SDA, SCL, V+ | I2C, V+ on servo rail |
| J6 | VL53L0X distance sensor | GND, VCC, SDA, SCL | I2C |
| J7 | Stop button | D2, GND | interrupt, internal pull-up |
| J8 | Touch sensor | GND, VCC, OUT | D4 |
| J9 | 12-LED ring | GND, +5V, DIN | D6 via R1 330 Ω |
| D1 + R2 | Status LED | | D7 via 1 kΩ |
| C1, C2 | 470 µF + 100 nF | servo rail | |
| C3 | 100 µF | +5 V logic rail | |

The servo rail (`SERVO_5V`) is kept separate from the Arduino's 5 V so servo current spikes cannot reset the board; grounds are shared.

## Status

- Parts are placed and every pad is assigned to its net.
- **Tracks are not routed yet.** Open `calm_companion_shield.kicad_pcb` in KiCad, then route with the Freerouting plugin (or import `calm_companion_shield.dsn` into Freerouting), make the power tracks 1 mm, run DRC, and export Gerbers for PCBWay.
- Not yet fabricated or tested.

To regenerate: `python3 hardware/build_board.py` (needs KiCad 7 installed).
