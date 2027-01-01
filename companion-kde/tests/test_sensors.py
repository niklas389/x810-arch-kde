# SPDX-License-Identifier: MIT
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
        latest = {"compass": (359.6,), "accelerometer": (0.1, -0.2, 9.81),
                  "gyroscope": (0.1, 0.0, -0.2), "magnetometer": (20.0, -30.0, 40.0), "light": (312.4,)}
        self.assertEqual(sensors_bridge.readings(latest, FakeLight()), {
            "heading": "360° N", "accelerometer": "+0.10  -0.20  +9.81",
            "acceleration": "9.81 m/s²", "orientation": "Left side up",
            "gyroscope": "+5.7  +0.0  -11.5", "rotation": "12.8 °/s",
            "magnetometer": "+20  -30  +40", "field": "54 µT", "light": "312 lux"})

    def test_light_sensor_that_has_not_reported_yet(self):
        self.assertEqual(sensors_bridge.readings({}, FakeLight())["light"],
                         "Waiting for the sensor…")

    def test_compass_points(self):
        self.assertEqual([sensors_bridge.point(degrees) for degrees in (0, 44, 90, 225, 338)],
                         ["N", "NE", "E", "SW", "N"])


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
        self.assertEqual(self.bridge.heading, 90.0)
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
