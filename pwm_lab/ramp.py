"""Speed ramp profiles.

Jumping straight to full duty slams the gearbox and spikes the supply
current, so the firmware walks duty up in steps. These helpers generate
the step lists the host can preview before sending anything.
"""


def linear_ramp(start_percent, target_percent, step_percent):
    """Duty values from start to target, moving at most step each tick."""
    for value in (start_percent, target_percent):
        if not 0.0 <= value <= 100.0:
            raise ValueError(f"duty out of range: {value}")
    if step_percent <= 0:
        raise ValueError("step must be positive")
    if start_percent == target_percent:
        return [float(start_percent)]
    direction = 1 if target_percent > start_percent else -1
    values = [float(start_percent)]
    current = float(start_percent)
    while current != target_percent:
        current += direction * step_percent
        if (direction > 0 and current > target_percent) or (
            direction < 0 and current < target_percent
        ):
            current = float(target_percent)
        values.append(round(current, 6))
    return values


def ramp_duration_seconds(steps, tick_ms):
    if steps < 1:
        raise ValueError("need at least one step")
    if tick_ms <= 0:
        raise ValueError("tick must be positive")
    return (steps - 1) * tick_ms / 1000.0


def trapezoidal_profile(target_rpm, accel_rpm_per_s, cruise_seconds,
                        decel_rpm_per_s=None, sample_hz=10):
    """(time_s, rpm) samples: accelerate, cruise, decelerate to zero."""
    if target_rpm <= 0 or accel_rpm_per_s <= 0 or cruise_seconds < 0:
        raise ValueError("target/accel must be positive, cruise >= 0")
    decel = decel_rpm_per_s if decel_rpm_per_s is not None else accel_rpm_per_s
    if decel <= 0 or sample_hz <= 0:
        raise ValueError("decel and sample rate must be positive")
    t_accel = target_rpm / accel_rpm_per_s
    t_decel = target_rpm / decel
    total = t_accel + cruise_seconds + t_decel
    samples = []
    steps = int(total * sample_hz)
    for i in range(steps + 1):
        t = i / sample_hz
        if t < t_accel:
            rpm = accel_rpm_per_s * t
        elif t < t_accel + cruise_seconds:
            rpm = target_rpm
        else:
            rpm = max(0.0, target_rpm - decel * (t - t_accel - cruise_seconds))
        samples.append((round(t, 4), round(rpm, 2)))
    if samples[-1][1] != 0.0:
        samples.append((round(total, 4), 0.0))
    return samples
