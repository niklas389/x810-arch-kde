# SPDX-License-Identifier: MIT
"""The pages of upstream's session service: S Pen and cover keyboard, with
the service played by the test."""
import unittest
from unittest import mock

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QPointingDevice, QTabletEvent, QWindow
from PySide6.QtWidgets import QApplication

from tests.fake_tablet import FakeHardwareClient, FakeTablet, application, wait_until

from galaxy_companion.hardware import HardwareState

from galaxy_companion_kde import hardware_service, pen_bridge
from galaxy_companion_kde.hardware_service import HardwareService
from galaxy_companion_kde.keyboard_bridge import KeyboardBridge
from galaxy_companion_kde.pen_bridge import PenBridge
from galaxy_companion_kde.settings_bridge import set_targets, targets

DOCKED = dict(pen_state="docked", pen_orientation="tip-left", bluetooth_available=True,
              pen_bluetooth_paired=True, pen_bluetooth_connected=True, gesture_available=True,
              pen_battery=83, pen_charging=True)


class Service(unittest.TestCase):
    def setUp(self):
        application()
        self.client = FakeHardwareClient()

    def test_missing_only_after_its_time_to_start(self):
        with mock.patch.object(hardware_service, "START_MS", 50):
            service = HardwareService(client=self.client)
            self.assertFalse(service.running)
            self.assertFalse(service.missing)
            self.assertTrue(wait_until(lambda: service.missing))

    def test_running_follows_the_service(self):
        service = HardwareService(client=self.client)
        changes = []
        service.changed.connect(lambda: changes.append(service.running))
        self.client.change(pen_state="docked")
        self.assertEqual(changes, [True])
        self.assertEqual(service.state["pen_state"], "docked")
        self.client.stop()
        self.assertEqual(changes, [True, False])


class Pen(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.client = FakeHardwareClient()
        self.settings = self.tablet.settings
        self.bridge = PenBridge(HardwareService(client=self.client), self.settings)
        self.addCleanup(setattr, self.bridge, "active", False)

    def test_without_the_service(self):
        status = self.bridge.status
        self.assertEqual(status["pen"], "Not inserted")
        self.assertEqual(status["remote"], "Bluetooth is off; remote gestures are unavailable")
        self.assertEqual(status["battery"]["text"], "Unknown")
        self.assertEqual(self.bridge.remote, {
            "bluetooth": False, "enabled": False, "pointer": False,
            "gestures": False, "pointerMode": False})

    def test_docked_and_ready(self):
        changes = []
        self.bridge.changed.connect(lambda: changes.append(True))
        self.client.change(**DOCKED)
        self.assertTrue(changes)
        status = self.bridge.status
        self.assertEqual(status["pen"], "Docked and charging")
        self.assertEqual(status["remote"], "Connected and ready for air gestures")
        self.assertEqual(status["battery"], {
            "icon": "battery-good-symbolic", "level": 83, "text": "83%", "note": ""})
        self.assertTrue(self.bridge.remote["gestures"])

    def test_phases_of_the_remote(self):
        def remote(requested=True, pointer=False, **state):
            return pen_bridge.remote_text(HardwareState(**state), requested, pointer)

        self.assertEqual(remote(bluetooth_available=True, requested=False),
                         "Bluetooth remote features are off")
        self.assertEqual(remote(bluetooth_available=True, pen_bluetooth_paired=True),
                         "Paired · Insert the S Pen to reconnect")
        self.assertEqual(remote(bluetooth_available=True, pen_state="docked"),
                         "Could not pair · Remove and reinsert S Pen")
        self.assertEqual(remote(bluetooth_available=True, pen_bluetooth_connected=True),
                         "Bluetooth connected · Preparing remote features")
        self.assertEqual(remote(pointer=True, **DOCKED), "Connected and ready for pointer mode")
        self.assertEqual(pen_bridge.pen_text(HardwareState(pen_state="paired"), True),
                         "Insert the S Pen to reconnect it")
        self.assertEqual(pen_bridge.pen_text(HardwareState(), True),
                         "Hardware service unavailable")

    def test_pointer_mode_shows_its_own_group(self):
        self.client.change(**DOCKED)
        self.bridge.setPointerMode(True)
        self.assertEqual(self.settings.get_string("spen-remote-mode"), "pointer")
        remote = self.bridge.remote
        self.assertEqual((remote["gestures"], remote["pointerMode"]), (False, True))

    def test_the_remote_switch_needs_bluetooth(self):
        self.bridge.setRemoteEnabled(False)
        self.assertTrue(self.settings.get_boolean("spen-remote-enabled"))
        self.client.change(bluetooth_available=True)
        self.bridge.setRemoteEnabled(False)
        self.assertFalse(self.settings.get_boolean("spen-remote-enabled"))
        self.assertFalse(self.bridge.remote["enabled"])

    def test_information(self):
        self.client.change(**DOCKED)
        self.bridge.active = True
        self.assertTrue(wait_until(lambda: len(self.bridge.info) == 10))
        info = {row["title"]: row["value"] for row in self.bridge.info}
        self.assertEqual(info, {
            "Pen": "S Pen (EJ-PX710)", "Dock": "Attached", "Charging": "Charging",
            "Position on the dock": "Tip to the left", "Bluetooth": "Connected",
            "Battery": "83 %", "Pressure levels": "4,096", "Tilt": "Yes, ±63 steps",
            "Digitizer grid": "26,312 × 16,440",
            "Digitizer": "Wacom EMR Digitizer, module 45"})

    def test_information_without_a_digitizer(self):
        info = {row["title"]: row["value"]
                for row in pen_bridge.info_rows(self.bridge._profile, HardwareState(), {}, {})}
        self.assertEqual(info, {"Pen": "S Pen (EJ-PX710)", "Bluetooth": "Bluetooth is off",
                                "Digitizer": "Not found"})

    def tablet_event(self, kind, pressure, buttons=Qt.MouseButton.NoButton):
        pen = QPointingDevice(
            "test pen", 7, QPointingDevice.DeviceType.Stylus, QPointingDevice.PointerType.Pen,
            QPointingDevice.Capability.Pressure | QPointingDevice.Capability.XTilt, 1, 2)
        self.addCleanup(pen.deleteLater)
        return QTabletEvent(kind, pen, QPointF(40, 50), QPointF(40, 50), pressure, 12.0, -8.0,
                            0.0, 0.0, 0.0, Qt.KeyboardModifier.NoModifier,
                            Qt.MouseButton.LeftButton, buttons)

    def test_the_pen_s_readings_reach_the_page(self):
        window = QWindow()
        self.bridge.watch(window)
        seen = []
        self.bridge.stylus.connect(lambda *values: seen.append(values))
        send = QApplication.sendEvent
        send(window, self.tablet_event(QEvent.Type.TabletMove, 0.0))
        self.assertEqual(seen, [])  # the page is not on screen
        self.bridge.active = True
        send(window, self.tablet_event(QEvent.Type.TabletMove, 0.0))
        send(window, self.tablet_event(QEvent.Type.TabletPress, 0.5, Qt.MouseButton.LeftButton))
        send(window, self.tablet_event(
            QEvent.Type.TabletMove, 0.75, Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton))
        send(window, self.tablet_event(QEvent.Type.TabletRelease, 0.0))
        self.assertEqual([values[3] for values in seen], ["move", "down", "move", "up"])
        self.assertEqual(seen[0], (40.0, 50.0, 0.0, "move",
                                   "Hovering · pressure 0 % · tilt 12°, -8° · button up"))
        self.assertEqual(seen[2][4], "Touching · pressure 75 % · tilt 12°, -8° · button pressed")
        self.assertTrue(seen[3][4].startswith("Hovering"))
        # The side button pressed in the air is a press for Qt, not a touch.
        del seen[:]
        send(window, self.tablet_event(QEvent.Type.TabletPress, 0.0, Qt.MouseButton.MiddleButton))
        send(window, self.tablet_event(QEvent.Type.TabletRelease, 0.0))
        self.assertEqual([values[3] for values in seen], ["move", "move"])
        self.assertEqual(seen[0][4], "Hovering · pressure 0 % · tilt 12°, -8° · button pressed")


class CoverKeyboard(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.client = FakeHardwareClient()
        self.settings = self.tablet.settings
        self.bridge = KeyboardBridge(HardwareService(client=self.client), self.settings)

    def test_no_cover_yet(self):
        self.assertFalse(self.bridge.cover["known"])

    def test_connected_cover(self):
        self.client.change(keyboard_present=True, keyboard_model="EF-DX825",
                           keyboard_name="Galaxy Tab S10+ | S9+ Book Cover Keyboard (AI Key)")
        cover = self.bridge.cover
        self.assertEqual(cover, {
            "known": True, "connected": True,
            "name": "Galaxy Tab S10+ | S9+ Book Cover Keyboard (AI Key)",
            "detail": "EF-DX825 · Connected", "aiKey": True})

    def test_remembered_cover(self):
        changes = []
        self.bridge.changed.connect(lambda: changes.append(True))
        self.settings.set_string("known-keyboard-model", "EF-DX815")
        self.assertTrue(changes)
        cover = self.bridge.cover
        self.assertEqual((cover["name"], cover["detail"], cover["connected"], cover["aiKey"]),
                         ("Samsung Book Cover Keyboard", "EF-DX815 · Disconnected", False, False))
        self.bridge.forget()
        self.assertFalse(self.bridge.cover["known"])

    def test_restoring_the_defaults_keeps_the_other_actions(self):
        self.settings.set_string("key-dex", "screenshot")
        self.settings.set_string("key-fn-f3", "command")
        set_targets(self.settings, {"key-fn-f3": "konsole", "gesture-swipe-up": "29+30"})
        self.bridge.restoreDefaults()
        self.assertEqual(self.settings.get_string("key-dex"), "none")
        self.assertEqual(self.settings.get_string("key-fn-f3"), "none")
        self.assertEqual(targets(self.settings), {"gesture-swipe-up": "29+30"})

    def test_compatible_covers(self):
        features = self.bridge.features
        self.assertEqual(features["coversDescription"], "These covers work with this Galaxy Tab S9+.")
        self.assertEqual(features["covers"][3], {
            "title": "Galaxy Tab S10+ | S9+ Book Cover Keyboard (AI Key)",
            "subtitle": "EF-DX825 · AI key, touchpad"})
        self.assertEqual(features["covers"][0]["subtitle"], "EF-DX810")
        self.assertEqual([key["setting"] for key in features["keys"] if key["aiKey"]],
                         ["key-galaxy-ai"])


if __name__ == "__main__":
    unittest.main()
