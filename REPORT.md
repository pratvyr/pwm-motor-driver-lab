# Report — pwm-motor-driver-lab — 2026-12-30

## Objective

Work out, in tested code, the numbers behind driving a DC motor from an
ESP32 through an H-bridge: what PWM frequency/resolution pairs the LEDC
peripheral can actually produce, what duty counts and average voltage a
given duty % means, how much duty dead-time steals, how to ramp speed
instead of step-changing it, how encoder pulse counting turns into RPM,
and which safety rules should sit between a command and the bridge. The
matching firmware sketch mirrors the same rules.

## How it works

- `calculations.py`: max LEDC frequency is 80 MHz / 2^resolution_bits;
  `validate_pwm_config` rejects impossible pairs instead of letting the
  firmware silently misbehave. `dead_time_analysis` computes period,
  lost duty (two transitions per period) and max effective duty, and
  rejects dead-time >= half the period.
- `ramp.py`: linear duty ramps that always land exactly on target, and
  trapezoidal (accel/cruise/decel) RPM profiles sampled at a set rate.
- `encoder.py`: RPM from pulses counted in a window, accounting for
  pulses-per-rev and gear ratio; a simulator generates edge timestamps
  (optional jitter, seeded) so estimation can be round-trip tested.
- `safety.py`: a small state machine — e-stop latches until manual
  reset, over-current/over-temperature trips and zeroes output,
  reversing above 5% duty is refused.
- `firmware/esp32_pwm_motor.ino`: LEDC at 20 kHz / 10-bit on both bridge
  inputs, 2 us dead-time on direction change, 5%-per-50 ms ramp,
  encoder ISR with 0.5 s RPM reporting, ADC current trip, e-stop pin,
  serial `F`/`R`/`S` commands.
- `main.py`: argparse CLI with `calc`, `ramp`, `encoder` and `demo`
  subcommands; errors exit non-zero with a plain message.

## Tests actually run

`python3 -m unittest discover -s tests -v` on 2026-12-30:
**22 tests, all passed** (7 calculation, 5 ramp, 5 encoder, 5 safety).
They cover endpoints (0%/100% duty counts), the frequency ceiling,
dead-time loss arithmetic (20 kHz, 1 us -> 4% loss), ramp landing on
target, trapezoidal shape, encoder simulation round-trip back to
300 rpm, e-stop latching, over-current trip, and reverse-at-speed
refusal. `python3 main.py demo` was also run; its real output is in the
README.

## Honest limitations

- **Firmware is not hardware-validated.** It has not been compiled in
  this environment or run on an ESP32. `ledcAttach`/`ledcWrite` assume
  the newer ESP32 Arduino core API; pin choices, the 0.5 V/A
  current-sense scaling and the 2 A trip are placeholders for a specific
  board I have not wired up yet.
- Average-voltage maths assumes ideal switches and ignores motor
  inductance, back-EMF and driver voltage drop, so real speed at a
  given duty will differ.
- Encoder simulation is steady-speed only; no acceleration, missed
  edges, or direction decoding (single channel).
- Safety thresholds are guesses until measured on hardware.

## Next steps

1. Compile and flash the sketch, spin a small motor, verify RPM readout
   against a phone tachometer app.
2. Measure the real current-sense scaling and set the trip from data.
3. Add a PI speed loop on the host model first, then in firmware.
