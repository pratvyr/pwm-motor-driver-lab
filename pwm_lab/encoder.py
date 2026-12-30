"""Quadrature-encoder RPM estimation, plus a pulse simulator.

On the bench I would count encoder edges in a fixed window. The
simulator lets me check the maths (and the quantisation error at low
RPM) before any hardware is wired up.
"""
import random


def estimate_rpm(pulse_count, window_seconds, pulses_per_rev, gear_ratio=1.0):
    """RPM of the output shaft from edges counted in a window."""
    if window_seconds <= 0:
        raise ValueError("window must be positive")
    if pulses_per_rev <= 0 or gear_ratio <= 0:
        raise ValueError("pulses_per_rev and gear_ratio must be positive")
    if pulse_count < 0:
        raise ValueError("pulse count cannot be negative")
    motor_revs = pulse_count / pulses_per_rev
    output_revs = motor_revs / gear_ratio
    return output_revs / window_seconds * 60.0


def rpm_resolution(window_seconds, pulses_per_rev, gear_ratio=1.0):
    """Smallest RPM change one extra counted pulse represents."""
    return estimate_rpm(1, window_seconds, pulses_per_rev, gear_ratio)


def simulate_encoder_pulses(rpm, duration_seconds, pulses_per_rev,
                            gear_ratio=1.0, jitter_fraction=0.0, seed=None):
    """Edge timestamps (seconds) for a shaft turning at a steady rpm."""
    if rpm < 0 or duration_seconds <= 0 or pulses_per_rev <= 0:
        raise ValueError("rpm >= 0, duration and ppr must be positive")
    if not 0.0 <= jitter_fraction < 1.0:
        raise ValueError("jitter_fraction must be in [0, 1)")
    if rpm == 0:
        return []
    rng = random.Random(seed)
    motor_rpm = rpm * gear_ratio
    edges_per_second = motor_rpm / 60.0 * pulses_per_rev
    interval = 1.0 / edges_per_second
    timestamps = []
    t = interval
    while t <= duration_seconds:
        offset = rng.uniform(-jitter_fraction, jitter_fraction) * interval
        timestamps.append(round(t + offset, 6))
        t += interval
    return timestamps
