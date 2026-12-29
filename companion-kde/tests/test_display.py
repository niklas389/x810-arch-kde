# SPDX-License-Identifier: MIT
import json
import subprocess
import unittest
from unittest import mock

from galaxy_companion import double_tap, touch_sensitivity

from tests.fake_tablet import FakeTablet, application, settle

from galaxy_companion_kde import display_bridge
from galaxy_companion_kde.auto_brightness import AutoBrightness
from galaxy_companion_kde.display_bridge import DisplayBridge
from galaxy_companion_kde.display_refresh import DisplayRefresh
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


class FakeRefresh:
    """display_refresh.DisplayRefresh without KWin."""

    def __init__(self, present=True):
        self.present, self.on, self.error = present, False, None

    def available(self):
        return self.present

    def saving(self):
        return self.on

    def set_saving(self, wanted):
        if self.error is None:
            self.on = wanted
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
        self.refresh = getattr(self, "refresh", None) or FakeRefresh()
        bridge = DisplayBridge(privileged=self.tablet.privileged, colour=self.colour,
                               brightness=self.brightness, refresh=self.refresh)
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

    def test_the_refresh_rate_follows_kwin(self):
        bridge = self.bridge()
        self.assertTrue(bridge.features["refreshRate"])
        self.assertFalse(bridge.savingRefresh)
        bridge.setSavingRefresh(True)
        self.assertTrue(self.refresh.on and bridge.savingRefresh)
        self.refresh.on = False             # changed in System Settings
        bridge.sync()
        self.assertFalse(bridge.savingRefresh)
        self.refresh.error = "no such output"
        bridge.setSavingRefresh(True)
        self.assertFalse(bridge.savingRefresh)
        self.assertEqual(self.failures, ["no such output"])

    def test_no_refresh_rate_without_both_modes(self):
        self.refresh = FakeRefresh(present=False)
        bridge = self.bridge()
        self.assertFalse(bridge.features["refreshRate"])
        bridge.setSavingRefresh(True)
        self.assertFalse(self.refresh.on)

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
                                    "autoBrightness": True, "refreshRate": True})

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


class Modes(unittest.TestCase):
    """display_refresh.DisplayRefresh and kscreen-doctor's answers."""

    def screen(self, current="1", name="DSI-1", enabled=True):
        size = {"height": 1752, "width": 2800}
        modes = [{"id": "1", "name": "2800x1752@120", "refreshRate": 120, "size": size},
                 {"id": "2", "name": "2800x1752@60", "refreshRate": 59.99, "size": size},
                 {"id": "3", "name": "2800x1752@30", "refreshRate": 30, "size": size},
                 {"id": "7", "name": "1400x876@60", "refreshRate": 60,
                  "size": {"height": 876, "width": 1400}}]
        return {"outputs": [{"name": name, "enabled": enabled, "currentModeId": current,
                             "modes": modes}]}

    def tool(self, screen, code=0, present=True):
        self.runs = []

        def run(arguments, **_options):
            self.runs.append(arguments[1])
            if arguments[1] == "-j":
                return subprocess.CompletedProcess(arguments, 0, json.dumps(screen), "")
            return subprocess.CompletedProcess(arguments, code, "", "not allowed" if code else "")
        return DisplayRefresh(run=run, which=lambda _name: "/usr/bin/tool" if present else None)

    def test_the_rate_is_read_and_set_as_a_mode_of_the_same_size(self):
        tool = self.tool(self.screen())
        self.assertTrue(tool.available())
        self.assertFalse(tool.saving())
        self.assertIsNone(tool.set_saving(True))
        self.assertEqual(self.runs[-1], "output.DSI-1.mode.2")
        self.assertIsNone(tool.set_saving(False))
        self.assertEqual(self.runs[-1], "output.DSI-1.mode.1")

    def test_sixty_and_below_count_as_saving(self):
        self.assertTrue(self.tool(self.screen(current="2")).saving())
        self.assertTrue(self.tool(self.screen(current="3")).saving())

    def test_a_refusal_is_said(self):
        self.assertEqual(self.tool(self.screen(), code=1).set_saving(True), "not allowed")

    def test_nothing_without_the_tool_the_screen_or_both_rates(self):
        self.assertFalse(self.tool(self.screen(), present=False).available())
        self.assertEqual(self.runs, [])
        self.assertFalse(self.tool(self.screen(name="HDMI-A-1")).available())
        self.assertFalse(self.tool(self.screen(enabled=False)).available())
        self.assertFalse(self.tool({"outputs": "?"}).available())
        low = self.screen(current="7")
        tool = self.tool(low)
        self.assertFalse(tool.available())
        self.assertEqual(tool.set_saving(False), "The screen has no 120 Hz mode.")
        self.assertEqual(self.runs, ["-j", "-j"])


class Shown(unittest.TestCase):
    def test_the_page_needs_one_of_its_parts(self):
        absent, still = FakeBrightness(present=False), FakeRefresh(present=False)
        with FakeTablet():
            self.assertTrue(display_bridge.available(FakeColour(False), absent, still))
            with mock.patch.object(touch_sensitivity, "available", lambda: False), \
                    mock.patch.object(double_tap, "available", lambda: False):
                self.assertFalse(display_bridge.available(FakeColour(False), absent, still))
                self.assertTrue(display_bridge.available(FakeColour(False), FakeBrightness(), still))
                self.assertTrue(display_bridge.available(FakeColour(), absent, still))
                self.assertTrue(display_bridge.available(FakeColour(False), absent, FakeRefresh()))


if __name__ == "__main__":
    unittest.main()
