// Calm Companion firmware for the Arduino UNO R4 WiFi (Renesas RA4M1).
//
// The laptop running Lemonade sends one command per line over USB serial:
//   FACE calm|listen|concern|happy   show an expression on the 12x8 LED matrix
//   BREATHE n                        n slow breathing cycles (face + head motion)
//   PAN +/-deg   TILT +/-deg         move the phone mount
//   NOD   LOOK center   HOME   STOP
// The big push-button on pin 2 is a hardware stop that always wins.

#include <Arduino_LED_Matrix.h>
#include <Servo.h>

const int PIN_PAN = 9, PIN_TILT = 10, PIN_HEAD = 11, PIN_STOP = 2;
const int PAN_HOME = 90, TILT_HOME = 90, HEAD_HOME = 90;

ArduinoLEDMatrix matrix;
Servo panServo, tiltServo, headServo;
int panPos = PAN_HOME, tiltPos = TILT_HOME, headPos = HEAD_HOME;
volatile bool stopped = false;

// 8 rows x 12 columns
byte face[8][12];

void drawFace(const char* mood, int open = 2) {
  memset(face, 0, sizeof(face));
  // eyes
  for (int r = 2; r < 2 + open; r++) { face[r][3] = face[r][8] = 1; }
  if (strcmp(mood, "concern") == 0) { face[1][2] = face[1][9] = 1; }  // raised brows
  if (strcmp(mood, "listen") == 0) { face[2][4] = face[2][7] = 1; }   // wide eyes
  // mouth
  if (strcmp(mood, "happy") == 0 || strcmp(mood, "calm") == 0) {
    face[5][3] = face[5][8] = 1;
    for (int c = 4; c <= 7; c++) face[6][c] = 1;
  } else if (strcmp(mood, "concern") == 0) {
    for (int c = 4; c <= 7; c++) face[6][c] = 1;
    face[5][4] = face[5][7] = 1;
  } else {
    for (int c = 5; c <= 6; c++) face[6][c] = 1;
  }
  matrix.renderBitmap(face, 8, 12);
}

// Eased move so motion never startles the person.
void easeTo(Servo& s, int& pos, int target) {
  target = constrain(target, 15, 165);
  int start = pos;
  for (int i = 1; i <= 30 && !stopped; i++) {
    float t = i / 30.0;
    float e = t < 0.5 ? 2 * t * t : 1 - pow(-2 * t + 2, 2) / 2;
    s.write(start + (target - start) * e);
    delay(15);
  }
  pos = target;
}

void breathe(int cycles) {
  for (int n = 0; n < cycles && !stopped; n++) {
    for (int b = 0; b <= 8 && !stopped; b++) {  // in: ring of light grows
      memset(face, 0, sizeof(face));
      for (int r = 4 - b / 2; r <= 3 + b / 2; r++)
        for (int c = 6 - b * 3 / 4; c <= 5 + b * 3 / 4; c++)
          if (r >= 0 && r < 8 && c >= 0 && c < 12) face[r][c] = 1;
      matrix.renderBitmap(face, 8, 12);
      headServo.write(HEAD_HOME - b);
      delay(450);
    }
    for (int b = 8; b >= 0 && !stopped; b--) {  // out: it fades
      memset(face, 0, sizeof(face));
      for (int r = 4 - b / 2; r <= 3 + b / 2; r++)
        for (int c = 6 - b * 3 / 4; c <= 5 + b * 3 / 4; c++)
          if (r >= 0 && r < 8 && c >= 0 && c < 12) face[r][c] = 1;
      matrix.renderBitmap(face, 8, 12);
      headServo.write(HEAD_HOME - b);
      delay(550);
    }
  }
  headPos = HEAD_HOME;
  drawFace("calm");
}

void nod() {
  int h = headPos;
  easeTo(headServo, headPos, h - 15);
  easeTo(headServo, headPos, h);
}

void onStopButton() { stopped = true; }

void setup() {
  Serial.begin(115200);
  matrix.begin();
  pinMode(PIN_STOP, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_STOP), onStopButton, FALLING);
  panServo.attach(PIN_PAN);
  tiltServo.attach(PIN_TILT);
  headServo.attach(PIN_HEAD);
  panServo.write(PAN_HOME);
  tiltServo.write(TILT_HOME);
  headServo.write(HEAD_HOME);
  drawFace("happy");
  Serial.println("READY");
}

void loop() {
  if (stopped) {
    drawFace("calm", 1);
    Serial.println("STOPPED");
    delay(1500);
    stopped = false;
  }
  if (!Serial.available()) return;
  String line = Serial.readStringUntil('\n');
  line.trim();
  int sp = line.indexOf(' ');
  String cmd = sp < 0 ? line : line.substring(0, sp);
  String arg = sp < 0 ? "" : line.substring(sp + 1);

  if (cmd == "FACE") drawFace(arg.c_str());
  else if (cmd == "BREATHE") breathe(max(1, (int)arg.toInt()));
  else if (cmd == "PAN") easeTo(panServo, panPos, panPos + arg.toInt());
  else if (cmd == "TILT") easeTo(tiltServo, tiltPos, tiltPos + arg.toInt());
  else if (cmd == "NOD") nod();
  else if (cmd == "LOOK") easeTo(headServo, headPos, HEAD_HOME);
  else if (cmd == "HOME") {
    easeTo(panServo, panPos, PAN_HOME);
    easeTo(tiltServo, tiltPos, TILT_HOME);
    easeTo(headServo, headPos, HEAD_HOME);
  } else if (cmd == "STOP") {
    stopped = true;
  }
  Serial.println("OK " + cmd);
}
