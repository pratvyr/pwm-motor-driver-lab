"""PWM maths for the ESP32 LEDC peripheral.

The LEDC timer runs off an 80 MHz clock. With B bits of duty resolution
the highest PWM frequency you can get is 80 MHz / 2**B, which is the
classic trade-off: more resolution steps, lower max frequency.
"""
APB_CLOCK_HZ = 80_000_000


def _check_duty(duty_percent):
    if not 0.0 <= duty_percent <= 100.0:
        raise ValueError(f"duty must be 0-100 %, got {duty_percent}")


def _check_resolution(resolution_bits):
    if not 1 <= resolution_bits <= 20:
        raise ValueError(f"resolution must be 1-20 bits, got {resolution_bits}")


def max_pwm_frequency(resolution_bits, clock_hz=APB_CLOCK_HZ):
    """Highest LEDC frequency achievable at this duty resolution."""
    _check_resolution(resolution_bits)
    if clock_hz <= 0:
        raise ValueError("clock must be positive")
    return clock_hz / (2 ** resolution_bits)


def duty_counts(duty_percent, resolution_bits):
    """Convert a duty percentage to the raw LEDC compare value."""
    _check_duty(duty_percent)
    _check_resolution(resolution_bits)
    max_counts = (2 ** resolution_bits) - 1
    return round(duty_percent / 100.0 * max_counts)


def duty_to_voltage(duty_percent, supply_volts):
    """Average voltage a DC motor sees at this duty (ideal switches)."""
    _check_duty(duty_percent)
    if supply_volts <= 0:
        raise ValueError("supply voltage must be positive")
    return duty_percent / 100.0 * supply_volts


def validate_pwm_config(frequency_hz, resolution_bits):
    """Raise if the ESP32 cannot actually produce this combination."""
    if frequency_hz <= 0:
        raise ValueError("frequency must be positive")
    limit = max_pwm_frequency(resolution_bits)
    if frequency_hz > limit:
        raise ValueError(
            f"{frequency_hz} Hz needs more than the {limit:.0f} Hz ceiling "
            f"at {resolution_bits}-bit resolution; drop the resolution"
        )
    return True


def dead_time_analysis(frequency_hz, dead_time_us):
    """How much of each period dead-time eats.

    Dead-time keeps both H-bridge switches off briefly during a
    transition so they never conduct together (shoot-through). It also
    steals effective duty, which matters at high switching frequencies.
    """
    if frequency_hz <= 0:
        raise ValueError("frequency must be positive")
    if dead_time_us < 0:
        raise ValueError("dead time cannot be negative")
    period_us = 1_000_000.0 / frequency_hz
    if dead_time_us >= period_us / 2:
        raise ValueError(
            f"dead time {dead_time_us} us is half the {period_us:.1f} us "
            "period or more; the bridge would never turn on"
        )
    # Two transitions per period, each losing one dead-time slice.
    lost_fraction = 2 * dead_time_us / period_us
    return {
        "period_us": period_us,
        "dead_time_us": dead_time_us,
        "lost_duty_percent": lost_fraction * 100.0,
        "max_effective_duty_percent": (1.0 - lost_fraction) * 100.0,
    }
