"""Safety interlocks between a speed command and the H-bridge.

Rules I want enforced in one place, on the host and mirrored in the
firmware: e-stop latches, over-current/over-temperature trip, and you
cannot flip direction at speed -- ramp to zero and dwell first, or the
bridge and gearbox take the hit.
"""


class SafetyError(Exception):
    pass


class SafetyInterlock:
    def __init__(self, max_current_a=2.0, max_temp_c=80.0,
                 direction_change_max_duty=5.0):
        self.max_current_a = max_current_a
        self.max_temp_c = max_temp_c
        self.direction_change_max_duty = direction_change_max_duty
        self.estop_latched = False
        self.tripped_reason = None
        self.current_direction = 0  # -1, 0 (stopped), +1
        self.current_duty = 0.0

    def press_estop(self):
        self.estop_latched = True
        self.current_duty = 0.0
        self.current_direction = 0

    def reset(self):
        """Manual reset only; a trip never clears itself."""
        self.estop_latched = False
        self.tripped_reason = None

    def check_sensors(self, current_a, temp_c):
        if current_a > self.max_current_a:
            self.tripped_reason = (
                f"over-current {current_a:.2f} A > {self.max_current_a:.2f} A")
        elif temp_c > self.max_temp_c:
            self.tripped_reason = (
                f"over-temperature {temp_c:.1f} C > {self.max_temp_c:.1f} C")
        if self.tripped_reason:
            self.current_duty = 0.0
            self.current_direction = 0
        return self.tripped_reason

    def command(self, direction, duty_percent):
        """Validate and record a drive command, or raise SafetyError."""
        if direction not in (-1, 0, 1):
            raise SafetyError(f"direction must be -1/0/1, got {direction}")
        if not 0.0 <= duty_percent <= 100.0:
            raise SafetyError(f"duty out of range: {duty_percent}")
        if self.estop_latched:
            raise SafetyError("e-stop is latched; reset it manually first")
        if self.tripped_reason:
            raise SafetyError(f"interlock tripped: {self.tripped_reason}")
        reversing = (
            direction != 0
            and self.current_direction != 0
            and direction != self.current_direction
        )
        if reversing and self.current_duty > self.direction_change_max_duty:
            raise SafetyError(
                f"cannot reverse at {self.current_duty:.0f}% duty; "
                "ramp to near zero first")
        self.current_direction = direction if duty_percent > 0 else 0
        self.current_duty = float(duty_percent) if direction != 0 else 0.0
        return {"direction": self.current_direction,
                "duty_percent": self.current_duty}
