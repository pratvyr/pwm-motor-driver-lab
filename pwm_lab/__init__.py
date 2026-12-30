"""Host-side calculations for the ESP32 PWM motor driver lab."""
from .calculations import duty_counts, duty_to_voltage, max_pwm_frequency
from .encoder import estimate_rpm, simulate_encoder_pulses
from .ramp import linear_ramp, trapezoidal_profile
from .safety import SafetyInterlock, SafetyError

__all__ = [
    "duty_counts", "duty_to_voltage", "max_pwm_frequency",
    "estimate_rpm", "simulate_encoder_pulses",
    "linear_ramp", "trapezoidal_profile",
    "SafetyInterlock", "SafetyError",
]
