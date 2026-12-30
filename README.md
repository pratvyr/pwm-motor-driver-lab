# pwm-motor-driver-lab

Host-side Python for working out ESP32 PWM/H-bridge motor settings before
touching hardware, plus the Arduino sketch those settings feed into. I'm a
2nd-year ECE student at DTU and I kept guessing duty/frequency numbers, so
this is me writing the maths down properly once.

**Honest status:** the Python side is tested. The firmware in
`firmware/esp32_pwm_motor.ino` is *not hardware-validated* — it has not run
on a real ESP32 or spun a real motor yet. Pin numbers and the current-sense
scaling are assumptions to check against an actual driver board.

## What's in here

- `pwm_lab/calculations.py` — LEDC frequency/resolution trade-off
  (80 MHz / 2^bits ceiling), duty % to compare counts, average motor
  voltage, dead-time duty loss.
- `pwm_lab/ramp.py` — linear duty ramps and trapezoidal RPM profiles, so
  the motor doesn't get slammed from 0 to full duty.
- `pwm_lab/encoder.py` — RPM estimation from encoder pulse counts, and a
  pulse simulator (with jitter) to check the maths and quantisation error.
- `pwm_lab/safety.py` — interlocks: latching e-stop, over-current /
  over-temperature trip, no reversing at speed.
- `firmware/esp32_pwm_motor.ino` — matching sketch: LEDC PWM on both
  H-bridge inputs, dead-time on direction change, encoder interrupt,
  serial commands `F<0-100>` / `R<0-100>` / `S`, e-stop and current trip.
- `main.py` — CLI over the Python parts.

## Run it

Python 3, standard library only.

```
python3 main.py demo
python3 main.py calc --frequency 20000 --resolution 10 --duty 60
python3 main.py ramp --target 80 --step 5
python3 main.py encoder --rpm 300 --window 0.5 --ppr 12 --gear 10
python3 -m unittest discover -s tests -v
```

Sample output from `python3 main.py demo` (actual run, 2026-12-30):

```
== PWM config ==
frequency        : 20000 Hz
resolution       : 10 bits
duty             : 60 % -> 614 counts
average voltage  : 7.20 V of 12.0 V
period           : 50.0 us
dead-time loss   : 4.00 % of duty
max effective    : 96.00 % duty

== Ramp ==
duty steps: 0 -> 10 -> 20 -> 30 -> 40 -> 50 -> 60
takes 0.30 s at 50 ms per tick
trapezoidal profile: 61 samples, peak 300 rpm, ends at t=6.0 s

== Encoder simulation ==
true rpm         : 300
pulses in 0.5 s : 300
estimated rpm    : 300.0
one-pulse step   : 1.00 rpm

== Safety interlocks ==
forward 60% : {'direction': 1, 'duty_percent': 60.0}
reverse 60% : blocked - cannot reverse at 60% duty; ramp to near zero first
stop        : {'direction': 0, 'duty_percent': 0.0}
reverse 40% : {'direction': -1, 'duty_percent': 40.0}
sensor check: over-current 3.10 A > 2.00 A
after trip  : blocked - interlock tripped: over-current 3.10 A > 2.00 A
```

## Things I learned / still fuzzy

- At 20 kHz with 1 us dead-time you lose 4% of your duty range. That was
  not obvious to me until I computed it.
- Encoder RPM resolution is set by window length: one pulse in 0.5 s with
  my assumed 12 ppr / 10:1 setup is exactly 1 rpm, but a shorter window
  for faster response makes low-speed readings jumpy.
- Next: actually wire it up, measure real current-sense scaling, then try
  closing the loop with a simple PI controller on measured RPM.
