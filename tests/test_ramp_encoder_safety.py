import unittest

from pwm_lab.encoder import estimate_rpm, rpm_resolution, simulate_encoder_pulses
from pwm_lab.ramp import linear_ramp, ramp_duration_seconds, trapezoidal_profile
from pwm_lab.safety import SafetyError, SafetyInterlock


class TestRamp(unittest.TestCase):
    def test_linear_ramp_up_lands_on_target(self):
        self.assertEqual(linear_ramp(0, 60, 10), [0, 10, 20, 30, 40, 50, 60])
        self.assertEqual(linear_ramp(0, 55, 10)[-1], 55)

    def test_linear_ramp_down_and_noop(self):
        self.assertEqual(linear_ramp(50, 0, 20), [50, 30, 10, 0])
        self.assertEqual(linear_ramp(30, 30, 10), [30])

    def test_ramp_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            linear_ramp(0, 120, 10)
        with self.assertRaises(ValueError):
            linear_ramp(0, 50, 0)

    def test_duration(self):
        self.assertAlmostEqual(ramp_duration_seconds(7, 50), 0.3)

    def test_trapezoidal_profile_shape(self):
        profile = trapezoidal_profile(300, 150, cruise_seconds=2.0)
        self.assertEqual(profile[0], (0.0, 0.0))
        self.assertEqual(max(r for _, r in profile), 300)
        self.assertEqual(profile[-1][1], 0.0)
        self.assertAlmostEqual(profile[-1][0], 6.0, places=1)


class TestEncoder(unittest.TestCase):
    def test_estimate_rpm(self):
        # 300 pulses, 12 ppr, 10:1 gear, 0.5 s -> 300 rpm output.
        self.assertAlmostEqual(estimate_rpm(300, 0.5, 12, 10), 300.0)

    def test_simulation_round_trip(self):
        pulses = simulate_encoder_pulses(300, 0.5, 12, gear_ratio=10, seed=1)
        estimated = estimate_rpm(len(pulses), 0.5, 12, 10)
        self.assertAlmostEqual(estimated, 300.0, delta=2.0)

    def test_zero_rpm_no_pulses(self):
        self.assertEqual(simulate_encoder_pulses(0, 1.0, 12), [])

    def test_resolution(self):
        self.assertAlmostEqual(rpm_resolution(0.5, 12, 10), 1.0)

    def test_invalid_window(self):
        with self.assertRaises(ValueError):
            estimate_rpm(10, 0, 12)


class TestSafety(unittest.TestCase):
    def test_reverse_at_speed_blocked(self):
        guard = SafetyInterlock()
        guard.command(1, 60)
        with self.assertRaises(SafetyError):
            guard.command(-1, 60)

    def test_reverse_after_stop_allowed(self):
        guard = SafetyInterlock()
        guard.command(1, 60)
        guard.command(0, 0)
        self.assertEqual(guard.command(-1, 40)["direction"], -1)

    def test_estop_latches_until_reset(self):
        guard = SafetyInterlock()
        guard.press_estop()
        with self.assertRaises(SafetyError):
            guard.command(1, 10)
        guard.reset()
        self.assertEqual(guard.command(1, 10)["duty_percent"], 10)

    def test_overcurrent_trips_and_blocks(self):
        guard = SafetyInterlock(max_current_a=2.0)
        guard.command(1, 50)
        self.assertIn("over-current", guard.check_sensors(3.0, 40))
        self.assertEqual(guard.current_duty, 0.0)
        with self.assertRaises(SafetyError):
            guard.command(1, 10)

    def test_bad_direction_rejected(self):
        with self.assertRaises(SafetyError):
            SafetyInterlock().command(2, 10)


if __name__ == "__main__":
    unittest.main()
