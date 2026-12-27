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


class FakeColour:
    """display_colour.DisplayColour without KWin."""

    def __init__(self, present=True):
        self.present, self.on, self.error = present, False, None

    def available(self):
        return self.present

    def natural(self):
        return self.on

    def set_natural(self, wanted):
        if self.error is None:
            self.on = wanted
        return self.error


class FakeBrightness:
    """auto_brightness.AutoBrightness without the command."""

    def __init__(self, present=True):
        self.present, self.on, self.error = present, True, None

    def available(self):
        return self.present

    def enabled(self):
        return self.on

    def set_enabled(self, wanted):
        if self.error is None:
            self.on = wanted
        return self.error


class System(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.failures = []

    def bridge(self, service_running=False):
        self.service = FakeTorchService(service_running)
        self.colour = getattr(self, "colour", None) or FakeColour()
        self.brightness = getattr(self, "brightness", None) or FakeBrightness()
        bridge = SystemBridge(privileged=self.tablet.privileged, api=self.service,
                              colour=self.colour, brightness=self.brightness)
        bridge.changeFailed.connect(self.failures.append)
        bridge.sync()
        return bridge

    def test_screen_colours_follow_kwin(self):
        bridge = self.bridge()
        self.assertTrue(bridge.features["displayColour"])
        self.assertFalse(bridge.naturalColours)
        bridge.setNaturalColours(True)
        self.assertTrue(self.colour.on and bridge.naturalColours)
        self.colour.on = False              # changed in System Settings
        bridge.sync()
        self.assertFalse(bridge.naturalColours)
        self.colour.error = "no such output"
        bridge.setNaturalColours(True)
        self.assertFalse(bridge.naturalColours)
        self.assertEqual(self.failures, ["no such output"])

    def test_automatic_brightness_follows_the_service_choice(self):
        bridge = self.bridge()
        self.assertTrue(bridge.features["autoBrightness"] and bridge.autoBrightness)
        bridge.setAutoBrightness(False)
        self.assertFalse(self.brightness.on or bridge.autoBrightness)
        self.brightness.on = True           # gts9p-auto-brightness on, in a terminal
        bridge.sync()
        self.assertTrue(bridge.autoBrightness)
        self.brightness.error = "read-only file system"
        bridge.setAutoBrightness(False)
        self.assertTrue(bridge.autoBrightness)
        self.assertEqual(self.failures, ["read-only file system"])

    def test_no_automatic_brightness_without_the_service(self):
        self.brightness = FakeBrightness(present=False)
        bridge = self.bridge()
        self.assertFalse(bridge.features["autoBrightness"])
        bridge.setAutoBrightness(False)
        self.assertTrue(self.brightness.on)

    def test_no_screen_colours_without_the_profile(self):
        self.colour = FakeColour(present=False)
        bridge = self.bridge()
        self.assertFalse(bridge.features["displayColour"])
        bridge.setNaturalColours(True)
        self.assertFalse(self.colour.on)

    def test_features(self):
        features = self.bridge().features
        self.assertTrue(features["flashlight"] and features["usbData"])
        self.assertTrue(features["touchSensitivity"])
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

    def test_touch_sensitivity_runs_the_battery_helper(self):
        bridge = self.bridge()
        self.assertEqual(bridge.touchSensitivity, {"enabled": False, "busy": False})
        bridge.setTouchSensitivity(True)
        self.assertEqual(bridge.touchSensitivity, {"enabled": True, "busy": True})
        self.assertEqual(self.tablet.helper_runs, [["charge-limit", "touch-sensitivity", "on"]])
        settle()
        self.assertEqual(bridge.touchSensitivity, {"enabled": True, "busy": False})
        bridge.setTouchSensitivity(True)  # already so
        self.assertEqual(len(self.tablet.helper_runs), 1)

    def test_a_refused_touch_sensitivity_change_goes_back(self):
        bridge = self.bridge()
        self.tablet.helper_failure = Refused("not authorized")
        bridge.setTouchSensitivity(True)
        settle()
        self.assertEqual(bridge.touchSensitivity, {"enabled": False, "busy": False})
        self.assertEqual(self.failures, [])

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
