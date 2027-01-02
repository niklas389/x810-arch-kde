# SPDX-License-Identifier: MIT
import math
import unittest

from gi.repository import Gio, GLib

from tests.fake_tablet import GPS_SKY, FakeReceiver, application, wait_until

from galaxy_companion_kde import gps_bridge
from galaxy_companion_kde.gps_bridge import GpsBridge, Receiver

NAN = math.nan
# In the sea: nobody's address.
POSITION = (-12.345678, 5.5, 3.6, 51.2, 0.5, 359.7, 1798848000000)


class Readings(unittest.TestCase):
    def test_signals_of_one_satellite_are_one_entry(self):
        entries = gps_bridge.satellites(GPS_SKY)
        self.assertEqual([entry["label"] for entry in entries], ["G7", "G14", "E3", "R92"])
        gps = entries[1]
        self.assertEqual((gps["name"], gps["details"], gps["signal"], gps["used"]),
                         ("GPS 14", "L1 C/A, L5", "44 dB-Hz", True))
        self.assertAlmostEqual(gps["level"], 0.88)

    def test_a_satellite_without_signal_or_place(self):
        entry = gps_bridge.satellites(GPS_SKY)[3]
        self.assertEqual((entry["signal"], entry["level"], entry["placed"], entry["details"]),
                         ("No signal", 0.0, False, ""))

    def test_systems_count_satellites_with_a_signal(self):
        self.assertEqual(gps_bridge.by_system(gps_bridge.satellites(GPS_SKY)), "GPS 2, Galileo 1")

    def test_an_unknown_system_is_left_out(self):
        self.assertEqual(gps_bridge.satellites([("new", 1, "", NAN, 40.0, 1.0, 1.0, True, True,
                                                 False, False)]), [])

    def test_position(self):
        values = {**gps_bridge.EMPTY, "Position": POSITION, "Accuracies": (4.4, NAN, NAN)}
        shown = gps_bridge.readings(values, True)
        self.assertEqual(shown["latitude"], "12.34568° S")
        self.assertEqual(shown["longitude"], "5.50000° E")
        self.assertEqual(shown["accuracy"], "± 4 m")
        self.assertEqual(shown["altitude"], "51 m ± 4 m")
        self.assertEqual(shown["speed"], "1.8 km/h")
        self.assertEqual(shown["direction"], "0° N")
        self.assertRegex(shown["time"], r"^\d\d:\d\d:\d\d$")

    def test_an_earlier_position_is_not_shown(self):
        values = {**gps_bridge.EMPTY, "Position": POSITION}
        shown = gps_bridge.readings(values, False)
        self.assertEqual({shown[name] for name in ("latitude", "longitude", "accuracy", "altitude",
                                                   "speed", "direction", "time")}, {"—"})


class Page(unittest.TestCase):
    def setUp(self):
        application()
        self.now = 100.0
        self.receiver = FakeReceiver()
        self.bridge = GpsBridge(receiver=self.receiver, clock=lambda: self.now)
        self.addCleanup(setattr, self.bridge, "active", False)

    def title(self):
        self.bridge._show()
        return self.bridge.readings["title"]

    def test_the_receiver_only_runs_while_the_page_is_shown(self):
        self.assertEqual(self.receiver.calls, [])
        self.bridge.active = True
        self.bridge.active = True
        self.bridge.active = False
        self.assertEqual(self.receiver.calls, ["start", "stop"])
        self.assertFalse(self.bridge._tick.isActive())

    def test_from_searching_to_found_to_lost(self):
        self.bridge.active = True
        self.receiver.changed({"State": "searching", "Position": POSITION})
        self.assertEqual(self.title(), "Searching… 0 s")
        self.assertEqual(self.bridge.readings["latitude"], "—")  # the service's old one
        self.now += 27.3
        self.receiver.changed({"State": "fixed", "Position": POSITION, "SatellitesUsed": 2})
        self.assertTrue(self.bridge.found)
        self.assertEqual(self.bridge.readings["text"], "Found in 27 seconds.")
        self.assertEqual(self.bridge.readings["latitude"], "12.34568° S")
        self.receiver.changed({"State": "searching"})
        self.assertEqual(self.title(), "Signal lost")
        self.assertEqual(self.bridge.readings["latitude"], "12.34568° S")
        self.now += 30
        self.receiver.changed({"State": "fixed"})
        self.assertEqual(self.bridge.readings["text"], "Found in 27 seconds.")

    def test_a_position_another_app_already_had_is_not_timed(self):
        self.bridge.active = True
        self.receiver.changed({"State": "fixed", "Position": POSITION})
        self.assertIn("Another app", self.bridge.readings["text"])

    def test_no_satellites_for_a_minute(self):
        self.bridge.active = True
        self.receiver.changed({"State": "searching"})
        self.now += 61
        self.assertEqual(self.title(), "Searching… 61 s")
        self.assertIn("Go outside", self.bridge.readings["text"])
        self.receiver.changed({"Satellites": GPS_SKY})
        self.title()
        self.assertIn("Receiving satellites", self.bridge.readings["text"])

    def test_coming_back_starts_afresh(self):
        self.bridge.active = True
        self.receiver.changed({"State": "fixed", "Position": POSITION, "Satellites": GPS_SKY})
        self.bridge.active = False
        self.assertEqual(self.bridge.satellites, [])
        self.assertEqual(self.bridge.readings["latitude"], "—")

    def test_failure(self):
        self.bridge.active = True
        self.receiver.failed("no service")
        self.assertTrue(self.bridge.failed)
        self.assertEqual(self.bridge.readings["title"], "GPS is not available")
        self.receiver.changed({"State": "searching"})
        self.assertFalse(self.bridge.failed)


class Service(unittest.TestCase):
    """Receiver against a stand-in for gts9p-gnssd on a bus of its own."""

    XML = """<node><interface name="org.dmail.Location1">
      <method name="Start"/><method name="Stop"/>
      <property name="State" type="s" access="read"/>
      <property name="Satellites" type="a(sqsddddbbbb)" access="read"/>
      <property name="Position" type="(ddddddx)" access="read"/></interface></node>"""

    def setUp(self):
        application()
        self.bus = Gio.TestDBus.new(Gio.TestDBusFlags.NONE)
        self.bus.up()
        self.addCleanup(self.bus.stop)
        self.calls, self.seen, self.failures = [], {}, []
        self.server = self.connect()
        self.server.register_object(
            "/org/dmail", Gio.DBusNodeInfo.new_for_xml(self.XML).interfaces[0],
            self.called, lambda _bus, _sender, _path, _interface, name: {
                "State": GLib.Variant("s", "searching"),
                "Satellites": GLib.Variant("a(sqsddddbbbb)", GPS_SKY),
                "Position": GLib.Variant("(ddddddx)", POSITION)}[name], None)
        self.receiver = Receiver(self.connect)

    def own(self):
        self.server.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                              "org.freedesktop.DBus", "RequestName",
                              GLib.Variant("(su)", ("org.dmail", 0)), None, 0, 2000, None)

    def connect(self):
        flags = Gio.DBusConnectionFlags
        return Gio.DBusConnection.new_for_address_sync(
            self.bus.get_bus_address(),
            flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None, None)

    def called(self, _bus, _sender, _path, _interface, method, _parameters, invocation):
        self.calls.append(method)
        invocation.return_value(None)

    def test_start_changes_and_stop(self):
        self.own()
        self.receiver.start(self.seen.update, self.failures.append)
        self.assertTrue(wait_until(lambda: "Satellites" in self.seen))
        self.assertEqual(self.calls, ["Start"])
        self.assertEqual(self.seen["State"], "searching")
        self.assertEqual(len(gps_bridge.satellites(self.seen["Satellites"])), 4)
        self.server.emit_signal(
            None, "/org/dmail", "org.freedesktop.DBus.Properties", "PropertiesChanged",
            GLib.Variant("(sa{sv}as)", ("org.dmail.Location1",
                                        {"State": GLib.Variant("s", "fixed")}, [])))
        self.assertTrue(wait_until(lambda: self.seen["State"] == "fixed"))
        self.receiver.stop()
        self.assertTrue(wait_until(lambda: self.calls == ["Start", "Stop"]))
        self.assertEqual(self.failures, [])

    def test_leaving_at_once_still_gives_the_receiver_back(self):
        self.own()
        self.receiver.start(self.seen.update, self.failures.append)
        self.receiver.stop()
        self.assertTrue(wait_until(lambda: self.calls == ["Start", "Stop"]))
        self.assertEqual((self.seen, self.failures), ({}, []))

    def test_without_the_service(self):
        self.receiver.start(self.seen.update, self.failures.append)
        self.assertTrue(wait_until(lambda: self.failures))
        self.receiver.stop()

    def test_a_service_that_ends(self):
        self.own()
        self.receiver.start(self.seen.update, self.failures.append)
        self.assertTrue(wait_until(lambda: self.seen))
        self.server.close_sync(None)
        self.assertTrue(wait_until(lambda: "the GPS service stopped" in self.failures))


if __name__ == "__main__":
    unittest.main()
