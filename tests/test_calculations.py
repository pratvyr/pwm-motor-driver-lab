import unittest

from pwm_lab.calculations import (
    dead_time_analysis, duty_counts, duty_to_voltage,
    max_pwm_frequency, validate_pwm_config)


class TestCalculations(unittest.TestCase):
    def test_max_frequency_halves_per_bit(self):
        self.assertEqual(max_pwm_frequency(10), 80_000_000 / 1024)
        self.assertEqual(max_pwm_frequency(11), max_pwm_frequency(10) / 2)

    def test_duty_counts_endpoints_and_midpoint(self):
        self.assertEqual(duty_counts(0, 10), 0)
        self.assertEqual(duty_counts(100, 10), 1023)
        self.assertEqual(duty_counts(50, 10), 512)  # round(511.5) -> 512

    def test_duty_to_voltage(self):
        self.assertAlmostEqual(duty_to_voltage(60, 12.0), 7.2)
        self.assertAlmostEqual(duty_to_voltage(0, 12.0), 0.0)

    def test_invalid_duty_rejected(self):
        with self.assertRaises(ValueError):
            duty_counts(101, 10)
        with self.assertRaises(ValueError):
            duty_to_voltage(-1, 12.0)

    def test_config_validation(self):
        self.assertTrue(validate_pwm_config(20_000, 10))
        with self.assertRaises(ValueError):
            validate_pwm_config(100_000, 10)  # ceiling is ~78 kHz

    def test_dead_time_loss(self):
        info = dead_time_analysis(20_000, 1.0)
        self.assertAlmostEqual(info["period_us"], 50.0)
        self.assertAlmostEqual(info["lost_duty_percent"], 4.0)
        self.assertAlmostEqual(info["max_effective_duty_percent"], 96.0)

    def test_dead_time_too_large_rejected(self):
        with self.assertRaises(ValueError):
            dead_time_analysis(20_000, 25.0)


if __name__ == "__main__":
    unittest.main()
