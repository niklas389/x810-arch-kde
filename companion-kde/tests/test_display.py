# SPDX-License-Identifier: MIT
import subprocess
import unittest
from unittest import mock

from galaxy_companion import double_tap, touch_sensitivity

from tests.fake_tablet import FakeTablet, application, settle

from galaxy_companion_kde import display_bridge
from galaxy_companion_kde.auto_brightness import AutoBrightness
from galaxy_companion_kde.display_bridge import DisplayBridge
from galaxy_companion_kde.helper import Refused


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
        self.factor = 1.0

    def available(self):
        return self.present

    def enabled(self):
        return self.on

    def set_enabled(self, wanted):
        if self.error is None:
            self.on = wanted
        return self.error

    def gain(self):
        return self.factor

    def reset(self):
        if self.error is None:
            self.factor = 1.0
        return self.error


class Display(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.failures = []

    def bridge(self):
        self.colour = getattr(self, "colour", None) or FakeColour()
        self.brightness = getattr(self, "brightness", None) or FakeBrightness()
        bridge = DisplayBridge(privileged=self.tablet.privileged, colour=self.colour,
                               brightness=self.brightness)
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

    def test_the_learned_brightness_is_said_and_forgotten(self):
        self.brightness = FakeBrightness()
        self.brightness.factor = 1.35
        bridge = self.bridge()
        self.assertTrue(bridge.brightnessLearned)
        self.assertEqual(bridge.brightnessLearnedText,
                         "Learned from your changes: 35 % brighter than the built-in levels.")
        bridge.resetAutoBrightness()
        self.assertEqual(self.brightness.factor, 1.0)
        self.assertFalse(bridge.brightnessLearned)
        self.assertEqual(bridge.brightnessLearnedText,
                         "Nothing learned: the built-in levels are in use.")
        self.assertEqual(self.failures, [])

    def test_a_learned_level_set_elsewhere_shows_when_the_page_does(self):
        bridge = self.bridge()
        self.assertFalse(bridge.brightnessLearned)
        self.brightness.factor = 0.6        # the slider in Plasma's panel
        bridge.sync()
        self.assertTrue(bridge.brightnessLearned)
        self.assertEqual(bridge.brightnessLearnedText,
                         "Learned from your changes: 40 % darker than the built-in levels.")

    def test_a_reset_that_fails_is_said_and_forgets_nothing(self):
        self.brightness = FakeBrightness()
        self.brightness.factor, self.brightness.error = 2.0, "read-only file system"
        bridge = self.bridge()
        bridge.resetAutoBrightness()
        self.assertTrue(bridge.brightnessLearned)
        self.assertEqual(self.failures, ["read-only file system"])

    def test_no_reset_without_the_service(self):
        self.brightness = FakeBrightness(present=False)
        self.brightness.factor = 2.0
        bridge = self.bridge()
        bridge.resetAutoBrightness()
        self.assertEqual(self.brightness.factor, 2.0)

    def test_features(self):
        features = self.bridge().features
        self.assertEqual(features, {"touchSensitivity": True, "displayColour": True,
                                    "autoBrightness": True})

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



class Command(unittest.TestCase):
    """auto_brightness.AutoBrightness and the command's answers."""

    def tool(self, answers):
        self.runs = []

        def run(arguments, **_options):
            self.runs.append(arguments[1])
            code, output = answers[arguments[1]]
            return subprocess.CompletedProcess(arguments, code, output, "no such file" if code else "")
        return AutoBrightness(run=run)

    def test_gain_and_reset(self):
        tool = self.tool({"gain": (0, "1.35\n"), "reset": (0, "")})
        self.assertEqual(tool.gain(), 1.35)
        self.assertIsNone(tool.reset())
        self.assertEqual(self.runs, ["gain", "reset"])

    def test_an_older_command_has_learned_nothing_to_show(self):
        tool = self.tool({"gain": (2, ""), "reset": (2, "")})
        self.assertEqual(tool.gain(), 1.0)
        self.assertEqual(tool.reset(), "no such file")


class Shown(unittest.TestCase):
    def test_the_page_needs_one_of_its_parts(self):
        absent = FakeBrightness(present=False)
        with FakeTablet():
            self.assertTrue(display_bridge.available(FakeColour(False), absent))
            with mock.patch.object(touch_sensitivity, "available", lambda: False), \
                    mock.patch.object(double_tap, "available", lambda: False):
                self.assertFalse(display_bridge.available(FakeColour(False), absent))
                self.assertTrue(display_bridge.available(FakeColour(False), FakeBrightness()))
                self.assertTrue(display_bridge.available(FakeColour(), absent))


if __name__ == "__main__":
    unittest.main()
