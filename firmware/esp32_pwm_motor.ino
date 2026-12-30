/*
 * ESP32 PWM H-bridge motor driver - bench sketch.
 *
 * NOT hardware-validated yet: written against the ESP32 LEDC API and
 * checked by reading, not by spinning a motor. Pin numbers and the
 * current-sense scaling need confirming against the actual driver
 * board before powering anything bigger than a toy motor.
 *
 * Wiring assumed:
 *   GPIO 25 -> H-bridge IN1 (PWM, forward)
 *   GPIO 26 -> H-bridge IN2 (PWM, reverse)
 *   GPIO 27 -> encoder channel A (interrupt)
 *   GPIO 34 -> current-sense analogue input (ADC1)
 *   GPIO 13 -> e-stop button to GND (INPUT_PULLUP)
 *
 * Serial commands (115200 baud):  F<0-100>  R<0-100>  S (stop)
 */
#include <Arduino.h>

static const int PIN_IN1 = 25;
static const int PIN_IN2 = 26;
static const int PIN_ENCODER = 27;
static const int PIN_CURRENT = 34;
static const int PIN_ESTOP = 13;

static const int PWM_FREQ_HZ = 20000;   // above audible whine
static const int PWM_RES_BITS = 10;     // 80 MHz / 2^10 = 78 kHz ceiling
static const int PWM_MAX_COUNTS = (1 << PWM_RES_BITS) - 1;
static const int DEAD_TIME_US = 2;      // both switches off on reversal
static const int RAMP_STEP_PERCENT = 5; // duty change per ramp tick
static const int RAMP_TICK_MS = 50;
static const float MAX_CURRENT_A = 2.0f;
// Placeholder scaling: 0.5 V per amp from the sense amplifier.
static const float CURRENT_VOLTS_PER_AMP = 0.5f;

volatile long encoderCount = 0;
static int currentDirection = 0;  // -1, 0, +1
static int currentDuty = 0;       // percent
static int targetDuty = 0;
static bool estopLatched = false;
static unsigned long lastRampMs = 0;
static unsigned long lastReportMs = 0;
static long lastEncoderCount = 0;

void IRAM_ATTR onEncoderEdge() { encoderCount++; }

static int dutyToCounts(int percent) {
  return (percent * PWM_MAX_COUNTS) / 100;
}

static void applyOutputs() {
  int counts = dutyToCounts(currentDuty);
  if (currentDirection > 0) {
    ledcWrite(PIN_IN1, counts);
    ledcWrite(PIN_IN2, 0);
  } else if (currentDirection < 0) {
    ledcWrite(PIN_IN1, 0);
    ledcWrite(PIN_IN2, counts);
  } else {
    ledcWrite(PIN_IN1, 0);
    ledcWrite(PIN_IN2, 0);
  }
}

static void hardStop() {
  currentDirection = 0;
  currentDuty = 0;
  targetDuty = 0;
  applyOutputs();
}

static float readCurrentAmps() {
  int raw = analogRead(PIN_CURRENT);          // 12-bit, ~3.3 V ref
  float volts = (raw / 4095.0f) * 3.3f;
  return volts / CURRENT_VOLTS_PER_AMP;
}

static void setTarget(int direction, int dutyPercent) {
  if (estopLatched) {
    Serial.println("blocked: e-stop latched, reset the board");
    return;
  }
  dutyPercent = constrain(dutyPercent, 0, 100);
  if (direction != 0 && currentDirection != 0 &&
      direction != currentDirection && currentDuty > 5) {
    Serial.println("blocked: ramp to near zero before reversing");
    return;
  }
  if (direction != currentDirection) {
    // Dead-time: both sides off briefly so the bridge never shoots through.
    ledcWrite(PIN_IN1, 0);
    ledcWrite(PIN_IN2, 0);
    delayMicroseconds(DEAD_TIME_US);
  }
  currentDirection = direction;
  targetDuty = dutyPercent;
}

void setup() {
  Serial.begin(115200);
  ledcAttach(PIN_IN1, PWM_FREQ_HZ, PWM_RES_BITS);
  ledcAttach(PIN_IN2, PWM_FREQ_HZ, PWM_RES_BITS);
  pinMode(PIN_ENCODER, INPUT_PULLUP);
  pinMode(PIN_ESTOP, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_ENCODER), onEncoderEdge, RISING);
  hardStop();
  Serial.println("pwm motor driver ready: F<0-100>, R<0-100>, S");
}

void loop() {
  if (digitalRead(PIN_ESTOP) == LOW && !estopLatched) {
    estopLatched = true;
    hardStop();
    Serial.println("E-STOP latched");
  }
  if (readCurrentAmps() > MAX_CURRENT_A && currentDuty > 0) {
    hardStop();
    Serial.println("over-current trip, stopped");
  }
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length() >= 1) {
      char cmd = toupper(line[0]);
      int value = line.substring(1).toInt();
      if (cmd == 'F') setTarget(1, value);
      else if (cmd == 'R') setTarget(-1, value);
      else if (cmd == 'S') hardStop();
      else Serial.println("unknown command");
    }
  }
  unsigned long now = millis();
  if (now - lastRampMs >= RAMP_TICK_MS) {
    lastRampMs = now;
    if (currentDuty < targetDuty)
      currentDuty = min(targetDuty, currentDuty + RAMP_STEP_PERCENT);
    else if (currentDuty > targetDuty)
      currentDuty = max(targetDuty, currentDuty - RAMP_STEP_PERCENT);
    applyOutputs();
  }
  if (now - lastReportMs >= 500) {
    lastReportMs = now;
    long count = encoderCount;
    long delta = count - lastEncoderCount;
    lastEncoderCount = count;
    // 12 pulses/rev on the motor shaft, 10:1 gearbox, 0.5 s window.
    float rpm = (delta / 12.0f / 10.0f) / 0.5f * 60.0f;
    Serial.printf("dir=%d duty=%d%% rpm=%.1f current=%.2fA\n",
                  currentDirection, currentDuty, rpm, readCurrentAmps());
  }
}
