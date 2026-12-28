# SPDX-License-Identifier: MIT
import unittest

from tests.fake_tablet import FakeTablet, application, settle

from galaxy_companion_kde.helper import Refused
from galaxy_companion_kde.system_bridge import SystemBridge


class FakeTorchService:
    """The service's Flashlight1 interface, as upstream's ApiInterface."""

    def __init__(self, connected):
        self.connected = connected
        self.level = 0
        self.calls = []
        self.error = None
        self.changed = None

    def connect(self, _signal, callback):
        self.changed = callback

    def get(self, name, default=None):
        return {"Level": self.level, "PreferredLevel": 200}.get(name, default)

    def call(self, method, args, done):
        self.calls.append((method, args.unpack()))
        if self.error is None:
            self.level = args.unpack()[0]
            self.changed(self)
        done(self.error)


class System(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.failures = []

    def bridge(self, service_running=False):
        self.service = FakeTorchService(service_running)
        bridge = SystemBridge(privileged=self.tablet.privileged, api=self.service)
        bridge.changeFailed.connect(self.failures.append)
        bridge.sync()
        return bridge

    def test_features(self):
        features = self.bridge().features
        self.assertTrue(features["flashlight"] and features["usbData"])
        self.assertNotIn("touchSensitivity", features)   # on Display & touch
        self.assertEqual(len(features["buttons"]), 6)

    def test_torch_without_the_service_writes_the_led(self):
        bridge = self.bridge()
        self.assertEqual(bridge.flashlight, {"on": False, "level": 128})
        bridge.setFlashlightOn(True)
        self.assertEqual(self.tablet.led_brightness, 128)
        self.assertTrue(bridge.flashlight["on"])
        bridge.setFlashlightLevel(40)
        self.assertEqual(self.tablet.led_brightness, 40)
        bridge.setFlashlightOn(False)
        self.assertEqual(self.tablet.led_brightness, 0)
        # The slider keeps the level for the next time.
        self.assertEqual(bridge.flashlight, {"on": False, "level": 40})
        self.assertEqual(self.failures, [])

    def test_moving_the_slider_while_off_lights_nothing(self):
        bridge = self.bridge()
        bridge.setFlashlightLevel(200)
        self.assertEqual(self.tablet.led_brightness, 0)
        bridge.setFlashlightOn(True)
        self.assertEqual(self.tablet.led_brightness, 200)

    def test_torch_through_the_service(self):
        bridge = self.bridge(service_running=True)
        self.assertEqual(bridge.flashlight, {"on": False, "level": 200})
        bridge.setFlashlightOn(True)
        self.assertEqual(self.service.calls, [("SetLevel", (200,))])
        self.assertEqual(self.tablet.led_brightness, 0)  # the service's job
        self.assertTrue(bridge.flashlight["on"])

    def test_a_tile_that_lights_the_torch_shows_here(self):
        bridge = self.bridge(service_running=True)
        self.service.level = 90
        self.service.changed(self.service)
        self.assertEqual(bridge.flashlight, {"on": True, "level": 90})

    def test_the_service_s_error_is_said(self):
        bridge = self.bridge(service_running=True)
        self.service.error = "the LED is busy"
        bridge.setFlashlightOn(True)
        self.assertEqual(self.failures, ["the LED is busy"])
        self.assertFalse(bridge.flashlight["on"])

    def test_usb_data_runs_the_helper_and_shows_the_truth(self):
        bridge = self.bridge()
        self.assertEqual(bridge.usbData, {"enabled": True, "busy": False})
        bridge.setUsbData(False)
        self.assertEqual(bridge.usbData, {"enabled": False, "busy": True})
        self.assertEqual(self.tablet.helper_runs, [["usb-data", "off"]])
        settle()
        self.assertEqual(bridge.usbData, {"enabled": False, "busy": False})
        bridge.setUsbData(False)  # already so
        self.assertEqual(len(self.tablet.helper_runs), 1)

    def test_a_dismissed_prompt_puts_the_switch_back_silently(self):
        bridge = self.bridge()
        self.tablet.helper_failure = Refused("not authorized")
        bridge.setUsbData(False)
        settle()
        self.assertEqual(bridge.usbData, {"enabled": True, "busy": False})
        self.assertEqual(self.failures, [])

    def test_a_failed_helper_is_said(self):
        bridge = self.bridge()
        self.tablet.helper_failure = "no gadget manager"
        bridge.setUsbData(False)
        settle()
        self.assertEqual(self.failures, ["no gadget manager"])
        self.assertTrue(bridge.usbData["enabled"])


if __name__ == "__main__":
    unittest.main()
