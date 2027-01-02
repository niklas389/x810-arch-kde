# SPDX-License-Identifier: MIT
import math
import unittest

from tests.fake_tablet import FakeLight, FakeTablet, application, sensor_stream, wait_until

from galaxy_companion_kde import sensors_bridge
from galaxy_companion_kde.sensors_bridge import SensorsBridge


class Readings(unittest.TestCase):
    def test_waiting(self):
        self.assertEqual(sensors_bridge.readings({}, None), {
            "heading": "Waiting for the sensor…", "accelerometer": "Waiting for the sensor…",
            "acceleration": "—", "orientation": "—",
            "gyroscope": "Waiting for the sensor…", "rotation": "—",
            "magnetometer": "Waiting for the sensor…", "field": "—", "light": "Not available"})

    def test_values(self):
        latest = {"accelerometer": (0.1, -0.2, 9.81),
                  "gyroscope": (0.1, 0.0, -0.2), "magnetometer": (20.0, -30.0, 40.0), "light": (312.4,)}
        self.assertEqual(sensors_bridge.readings(latest, FakeLight(), 359.6), {
            "heading": "0° N", "accelerometer": "+0.10  -0.20  +9.81",
            "acceleration": "9.81 m/s²", "orientation": "Left side up",
            "gyroscope": "+5.7  +0.0  -11.5", "rotation": "12.8 °/s",
            "magnetometer": "+20  -30  +40", "field": "54 µT", "light": "312 lux"})

    def test_light_sensor_that_has_not_reported_yet(self):
        self.assertEqual(sensors_bridge.readings({}, FakeLight())["light"],
                         "Waiting for the sensor…")

    def test_compass_points(self):
        self.assertEqual([sensors_bridge.point(degrees) for degrees in (0, 44, 90, 225, 338)],
                         ["N", "NE", "E", "SW", "N"])


class TurningDial(unittest.TestCase):
    """The dial at 60 frames a second, with the sensors' own timing."""

    FLAT = (0.0, 0.0, 9.81)

    def run_turn(self, rate, seconds, start=350.0, gyroscope=True, accel=FLAT, axis=2):
        """Turn clockwise at `rate` for `seconds`, then rest; [(time, true, shown)]."""
        heading, frames = sensors_bridge.Heading(), []
        true = lambda t: start + rate * min(max(t - 1.0, 0.0), seconds)
        compass = gyro = 0.0
        for step in range(int((seconds + 4.0) * 1000)):
            now = step / 1000.0
            if gyroscope and now >= gyro:
                gyro += 0.0093
                turning = 1.0 <= now < 1.0 + seconds
                axes = [0.0, 0.0, 0.0]
                axes[axis] = -math.radians(rate) if turning else 0.0025
                heading.add_turn(axes, accel, now)
            if now >= compass:
                compass += 0.2
                heading.add_compass(true(now - 0.1) % 360.0, now)
            if step % 16 == 0:
                frames.append((now, true(now), heading.value(now)))
        return frames

    def steps(self, frames):
        return [abs(sensors_bridge.turn(b[2] - a[2])) for a, b in zip(frames, frames[1:])]

    def error(self, frames):
        return [abs(sensors_bridge.turn(shown - true)) for _now, true, shown in frames]

    def test_follows_a_turn_without_steps_or_delay(self):
        for rate in (20.0, 90.0, -90.0, 300.0):
            with self.subTest(rate=rate):
                frames = self.run_turn(rate, 2.0)
                self.assertLess(max(self.steps(frames)), abs(rate) * 0.016 * 1.5 + 0.1)
                self.assertLess(max(self.error(frames)), 6.0)
                self.assertLess(self.error(frames)[-1], 0.5)

    def test_rests_when_the_tablet_rests(self):
        self.assertLess(max(self.steps(self.run_turn(0.0, 1.0))), sensors_bridge.DIAL_STEP)

    def test_turns_the_same_way_when_held_upright(self):
        frames = self.run_turn(90.0, 2.0, accel=(0.0, 9.81, 0.0), axis=1)
        self.assertLess(max(self.error(frames)), 6.0)

    def test_glides_without_a_gyroscope(self):
        frames = self.run_turn(45.0, 2.0, gyroscope=False)
        self.assertLess(max(self.steps(frames)), 2.5)
        self.assertLess(self.error(frames)[-1], 0.5)

    def test_nothing_to_show_before_the_first_heading(self):
        heading = sensors_bridge.Heading()
        heading.add_turn((0.0, 0.0, 1.0), self.FLAT, 0.0)
        self.assertIsNone(heading.value(0.1))


class Sensors(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.lights = []

        def light():
            self.lights.append(FakeLight())
            return self.lights[-1]

        self.bridge = SensorsBridge(stream=sensor_stream, light=light)
        self.addCleanup(setattr, self.bridge, "active", False)

    def test_nothing_runs_until_the_page_is_shown(self):
        self.assertFalse(self.bridge.active)
        self.assertEqual(self.lights, [])
        self.assertFalse(self.bridge.hasHeading)
        self.assertEqual(self.bridge.readings["heading"], "Waiting for the sensor…")

    def test_streams_are_read_while_shown(self):
        self.bridge.active = True
        self.assertTrue(self.lights[0].claimed)
        self.assertTrue(wait_until(lambda: self.bridge.readings["field"] != "—"
                                   and self.bridge.hasHeading
                                   and self.bridge.readings["acceleration"] != "—"
                                   and self.bridge.readings["light"] == "312 lux"))
        self.assertAlmostEqual(self.bridge.heading, 90.0, delta=0.5)
        readings = self.bridge.readings
        self.assertEqual(readings["heading"], "90° E")
        self.assertEqual(readings["accelerometer"], "+0.10  -0.20  +9.81")
        self.assertEqual(readings["light"], "312 lux")

    def test_leaving_the_page_stops_the_streams(self):
        self.bridge.active = True
        streams = self.bridge._streams
        self.assertTrue(wait_until(lambda: all(stream.process for stream in streams)))
        self.bridge.active = False
        self.assertFalse(self.lights[0].claimed)
        self.assertTrue(all(stream.process is None and not stream.running for stream in streams))
        self.bridge.active = True  # and back: the same streams start again
        self.assertEqual(len(self.lights), 1)
        self.assertTrue(all(stream.running for stream in streams))


if __name__ == "__main__":
    unittest.main()
