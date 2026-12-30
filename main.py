#!/usr/bin/env python3
"""CLI for the PWM motor driver lab. Run: python3 main.py demo"""
import argparse
import sys

from pwm_lab.calculations import (
    dead_time_analysis, duty_counts, duty_to_voltage, validate_pwm_config)
from pwm_lab.encoder import estimate_rpm, rpm_resolution, simulate_encoder_pulses
from pwm_lab.ramp import linear_ramp, ramp_duration_seconds, trapezoidal_profile
from pwm_lab.safety import SafetyError, SafetyInterlock


def cmd_calc(args):
    validate_pwm_config(args.frequency, args.resolution)
    print(f"frequency        : {args.frequency} Hz")
    print(f"resolution       : {args.resolution} bits")
    print(f"duty             : {args.duty} % -> {duty_counts(args.duty, args.resolution)} counts")
    print(f"average voltage  : {duty_to_voltage(args.duty, args.supply):.2f} V of {args.supply} V")
    info = dead_time_analysis(args.frequency, args.dead_time_us)
    print(f"period           : {info['period_us']:.1f} us")
    print(f"dead-time loss   : {info['lost_duty_percent']:.2f} % of duty")
    print(f"max effective    : {info['max_effective_duty_percent']:.2f} % duty")


def cmd_ramp(args):
    steps = linear_ramp(args.start, args.target, args.step)
    print("duty steps:", " -> ".join(f"{s:g}" for s in steps))
    print(f"takes {ramp_duration_seconds(len(steps), args.tick_ms):.2f} s "
          f"at {args.tick_ms} ms per tick")
    profile = trapezoidal_profile(args.target_rpm, args.accel, args.cruise)
    print(f"trapezoidal profile: {len(profile)} samples, "
          f"peak {max(r for _, r in profile):g} rpm, "
          f"ends at t={profile[-1][0]} s")


def cmd_encoder(args):
    pulses = simulate_encoder_pulses(
        args.rpm, args.window, args.ppr, args.gear,
        jitter_fraction=args.jitter, seed=42)
    estimated = estimate_rpm(len(pulses), args.window, args.ppr, args.gear)
    print(f"true rpm         : {args.rpm}")
    print(f"pulses in {args.window} s : {len(pulses)}")
    print(f"estimated rpm    : {estimated:.1f}")
    print(f"one-pulse step   : {rpm_resolution(args.window, args.ppr, args.gear):.2f} rpm")


def cmd_demo(_args):
    print("== PWM config ==")
    cmd_calc(argparse.Namespace(frequency=20000, resolution=10, duty=60,
                                supply=12.0, dead_time_us=1.0))
    print("\n== Ramp ==")
    cmd_ramp(argparse.Namespace(start=0, target=60, step=10, tick_ms=50,
                                target_rpm=300, accel=150, cruise=2.0))
    print("\n== Encoder simulation ==")
    cmd_encoder(argparse.Namespace(rpm=300, window=0.5, ppr=12, gear=10,
                                   jitter=0.05))
    print("\n== Safety interlocks ==")
    guard = SafetyInterlock()
    print("forward 60% :", guard.command(1, 60))
    try:
        guard.command(-1, 60)
    except SafetyError as exc:
        print("reverse 60% : blocked -", exc)
    print("stop        :", guard.command(0, 0))
    print("reverse 40% :", guard.command(-1, 40))
    print("sensor check:", guard.check_sensors(current_a=3.1, temp_c=45)
          or "ok")
    try:
        guard.command(1, 20)
    except SafetyError as exc:
        print("after trip  : blocked -", exc)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("calc"); p.set_defaults(func=cmd_calc)
    p.add_argument("--frequency", type=int, default=20000)
    p.add_argument("--resolution", type=int, default=10)
    p.add_argument("--duty", type=float, default=60)
    p.add_argument("--supply", type=float, default=12.0)
    p.add_argument("--dead-time-us", type=float, default=1.0)
    p = sub.add_parser("ramp"); p.set_defaults(func=cmd_ramp)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--target", type=float, default=60)
    p.add_argument("--step", type=float, default=10)
    p.add_argument("--tick-ms", type=float, default=50)
    p.add_argument("--target-rpm", type=float, default=300)
    p.add_argument("--accel", type=float, default=150)
    p.add_argument("--cruise", type=float, default=2.0)
    p = sub.add_parser("encoder"); p.set_defaults(func=cmd_encoder)
    p.add_argument("--rpm", type=float, default=300)
    p.add_argument("--window", type=float, default=0.5)
    p.add_argument("--ppr", type=int, default=12)
    p.add_argument("--gear", type=float, default=10)
    p.add_argument("--jitter", type=float, default=0.0)
    p = sub.add_parser("demo"); p.set_defaults(func=cmd_demo)
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except (ValueError, SafetyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
