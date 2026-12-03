"""Generate the Calm Companion shield PCB for the Arduino UNO R4 WiFi (KiCad 7).

    python3 hardware/build_board.py          # writes hardware/calm_companion_shield.kicad_pcb + .dsn

Routing is done with Freerouting (see hardware/README.md). Everything is
through-hole so it can be hand-soldered.

Nets
  SERVO_5V  external 5 V / 3 A from the screw terminal; feeds servos and the PCA9685 V+ rail only
  +5V       Arduino 5 V; logic for NeoPixel ring, touch sensor, I2C boards
  GND       common ground (servo supply and Arduino)
  D9/D10/D11  head, pan and tilt servo signals
  D2        hardware stop button (interrupt, internal pull-up)
  D6        NeoPixel ring data through a 330 ohm series resistor
  D4        capacitive touch sensor output
  D7        status LED
  SDA/SCL   I2C for the VL53L0X distance sensor and the PCA9685 servo driver
"""

from pathlib import Path

import pcbnew

FP = "/usr/share/kicad/footprints"
OUT = Path(__file__).resolve().parent
MM = pcbnew.FromMM

board = pcbnew.BOARD()
board.GetDesignSettings().SetCopperLayerCount(2)
nets: dict[str, pcbnew.NETINFO_ITEM] = {}


def net(name: str) -> pcbnew.NETINFO_ITEM:
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


def place(lib: str, name: str, ref: str, value: str, x: float, y: float, pins: dict, rot: float = 0):
    fp = pcbnew.FootprintLoad(f"{FP}/{lib}.pretty", name)
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    if rot:
        fp.SetOrientationDegrees(rot)
    board.Add(fp)
    for pad in fp.Pads():
        if pad.GetNumber() in pins:
            pad.SetNet(net(pins[pad.GetNumber()]))
    return fp


# Arduino UNO shield headers (pad numbers from KiCad's Arduino_UNO_R3 symbol)
place("Module", "Arduino_UNO_R3", "A1", "Arduino UNO R4 WiFi", 0, 0, {
    "4": "+3V3", "5": "+5V", "6": "GND", "7": "GND",
    "17": "D2", "19": "D4", "21": "D6", "22": "D7",
    "24": "D9", "25": "D10", "26": "D11", "29": "GND",
    "31": "SDA", "32": "SCL", "13": "SDA", "14": "SCL",
})

# Servo power input and bulk decoupling
place("TerminalBlock", "TerminalBlock_bornier-2_P5.08mm", "J1", "SERVO 5V IN", -20, 8, {"1": "SERVO_5V", "2": "GND"})
place("Capacitor_THT", "CP_Radial_D10.0mm_P5.00mm", "C1", "470uF 10V", -21, 21, {"1": "SERVO_5V", "2": "GND"})
place("Capacitor_THT", "C_Disc_D5.0mm_W2.5mm_P5.00mm", "C2", "100nF", -21, 31, {"1": "SERVO_5V", "2": "GND"})

# Servo headers: GND, V+, signal (standard servo order)
for i, (ref, sig, label) in enumerate([("J2", "D9", "HEAD"), ("J3", "D10", "PAN"), ("J4", "D11", "TILT")]):
    place("Connector_PinHeader_2.54mm", "PinHeader_1x03_P2.54mm_Vertical", ref, f"SERVO {label}",
          2 + i * 6, 34, {"1": "GND", "2": "SERVO_5V", "3": sig})

# PCA9685 servo driver: GND, VCC (logic), SDA, SCL, V+ (servo rail)
place("Connector_PinHeader_2.54mm", "PinHeader_1x05_P2.54mm_Vertical", "J5", "PCA9685", -12, 20,
      {"1": "GND", "2": "+5V", "3": "SDA", "4": "SCL", "5": "SERVO_5V"})
# VL53L0X distance sensor: GND, VCC, SDA, SCL
place("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", "J6", "VL53L0X", -5, 20,
      {"1": "GND", "2": "+5V", "3": "SDA", "4": "SCL"})
# Stop button: D2 to GND
place("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", "J7", "STOP BUTTON", 26, 34, {"1": "D2", "2": "GND"})
# Touch sensor: GND, VCC, OUT
place("Connector_PinHeader_2.54mm", "PinHeader_1x03_P2.54mm_Vertical", "J8", "TOUCH", 32, 34, {"1": "GND", "2": "+5V", "3": "D4"})
# NeoPixel ring: GND, +5V, DIN (through R1)
place("Connector_PinHeader_2.54mm", "PinHeader_1x03_P2.54mm_Vertical", "J9", "LED RING", 32, 14, {"1": "GND", "2": "+5V", "3": "NEO_DIN"})
place("Resistor_THT", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R1", "330", 14, 26, {"1": "D6", "2": "NEO_DIN"})
place("Capacitor_THT", "CP_Radial_D6.3mm_P2.50mm", "C3", "100uF 10V", 24, 14, {"1": "+5V", "2": "GND"})
# Status LED on D7
place("Resistor_THT", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R2", "1k", 2, 8, {"1": "D7", "2": "LED_A"})
place("LED_THT", "LED_D5.0mm", "D1", "STATUS", 16, 8, {"1": "GND", "2": "LED_A"})

# Board outline matching the UNO footprint
x0, y0, x1, y1 = -27.94, -2.54, 40.64, 50.8
for (ax, ay), (bx, by) in zip([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(x1, y0), (x1, y1), (x0, y1), (x0, y0)]):
    seg = pcbnew.PCB_SHAPE(board)
    seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
    seg.SetLayer(pcbnew.Edge_Cuts)
    seg.SetWidth(MM(0.1))
    seg.SetStart(pcbnew.VECTOR2I(MM(ax), MM(ay)))
    seg.SetEnd(pcbnew.VECTOR2I(MM(bx), MM(by)))
    board.Add(seg)

# Silkscreen title
txt = pcbnew.PCB_TEXT(board)
txt.SetText("CALM COMPANION v0.1  alenza.dev")
txt.SetLayer(pcbnew.F_SilkS)
txt.SetPosition(pcbnew.VECTOR2I(MM(6), MM(44)))
txt.SetTextSize(pcbnew.VECTOR2I(MM(1.2), MM(1.2)))
board.Add(txt)

# Design rules: 0.5 mm default tracks; power nets widened after routing
ds = board.GetDesignSettings()
dflt = ds.m_NetSettings.m_DefaultNetClass
dflt.SetTrackWidth(MM(0.5))
dflt.SetClearance(MM(0.25))

pcb = OUT / "calm_companion_shield.kicad_pcb"
board.Save(str(pcb))
pcbnew.ExportSpecctraDSN(board, str(OUT / "calm_companion_shield.dsn"))
print("wrote", pcb)
