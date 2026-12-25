# SPDX-License-Identifier: MIT
"""Preferences and the action chooser: upstream's GSettings in memory."""
import unittest
from unittest import mock

from gi.repository import Gio, GioUnix
from PySide6.QtCore import Qt

from tests.fake_tablet import FakeTablet, application
from tests.upstream_source import table

from galaxy_companion_kde import keys
from galaxy_companion_kde.actions_bridge import ActionsBridge
from galaxy_companion_kde.keyboard_bridge import special_keys
from galaxy_companion_kde.pen_bridge import gestures
from galaxy_companion_kde.settings_bridge import SettingsBridge, set_targets, targets
from galaxy_companion_kde.system_bridge import buttons


class UpstreamTables(unittest.TestCase):
    """This window's copies of what upstream keeps in its GTK modules."""

    def test_keys(self):
        self.assertEqual(keys.MODIFIERS, table("key_selector.py", "MODIFIERS"))
        self.assertEqual(keys.KEY_ROWS, table("key_selector.py", "KEY_ROWS"))

    def test_hardware_buttons(self):
        ours = tuple((row["setting"], row["title"], row["subtitle"]) for row in buttons())
        self.assertEqual(ours, table("window.py", "HARDWARE_BUTTONS"))

    def test_gestures(self):
        ours = tuple((row["setting"].removeprefix("gesture-"), row["title"], row["subtitle"])
                     for row in gestures())
        self.assertEqual(ours, table("window.py", "GESTURES"))

    def test_special_keys(self):
        self.assertEqual(special_keys(), table("window.py", "KEYS"))


class Keys(unittest.TestCase):
    def test_chords(self):
        self.assertEqual(keys.parse_chord("29+42+30"), (29, 42, 30))
        self.assertEqual(keys.parse_chord("29+x"), ())
        self.assertEqual(keys.parse_chord("768"), ())
        self.assertEqual(keys.parse_chord(""), ())
        self.assertEqual(keys.chord_label("29+42+30"), "Ctrl + Shift + A")
        self.assertEqual(keys.chord_label("600"), "Key 600")
        self.assertEqual(keys.chord_label(""), "No key selected")

    def test_modifiers_come_first_in_the_table_s_order(self):
        self.assertEqual(keys.chord([125, 29], 30), "29+125+30")
        self.assertEqual(keys.chord([42], 0), "42")
        self.assertEqual(keys.chord([], 0), "")
        self.assertEqual(keys.split_chord("29+125+30"), ([29, 125], 30))
        self.assertEqual(keys.split_chord("firefox.desktop"), ([], 0))

    def test_a_key_pressed_on_a_real_keyboard(self):
        self.assertEqual(keys.physical_key(Qt.Key.Key_Control, 37), ("modifier", 29))
        self.assertEqual(keys.physical_key(Qt.Key.Key_A, 38), ("key", 30))
        self.assertIsNone(keys.physical_key(Qt.Key.Key_A, 0))


class Preferences(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.settings = self.tablet.settings
        self.bridge = SettingsBridge(self.settings)
        self.changes = []
        self.bridge.changed.connect(lambda: self.changes.append(True))

    def test_values_are_upstream_s_defaults(self):
        values = self.bridge.values
        self.assertIs(values["pen-dock-popup"], True)
        self.assertEqual(values["pointer-sensitivity"], 100)
        self.assertEqual(values["spen-remote-mode"], "gestures")
        self.assertEqual(values["action-targets"], {})

    def test_setters_write_and_announce(self):
        self.bridge.setBoolean("pen-dock-popup", False)
        self.bridge.setInt("pointer-sensitivity", 250)
        self.bridge.setString("spen-remote-mode", "pointer")
        self.assertFalse(self.settings.get_boolean("pen-dock-popup"))
        self.assertEqual(self.settings.get_int("pointer-sensitivity"), 250)
        self.assertEqual(self.bridge.values["spen-remote-mode"], "pointer")
        self.assertEqual(len(self.changes), 3)

    def test_a_change_made_elsewhere_is_shown(self):
        self.settings.set_boolean("notification-haptics-enabled", False)
        self.assertIs(self.bridge.values["notification-haptics-enabled"], False)
        self.assertEqual(len(self.changes), 1)


class Actions(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.settings = self.tablet.settings
        self.bridge = ActionsBridge(self.settings, applications=lambda: [
            {"id": "org.kde.dolphin.desktop", "name": "Dolphin", "icon": "system-file-manager"}])

    def test_each_kind_of_setting_has_its_own_list(self):
        def ids(setting):
            return [choice["action"] for choice in self.bridge.choices(setting)]

        self.assertEqual(ids("button-power-double")[:3], ["none", "app", "key"])
        self.assertEqual(ids("key-dex")[:3], ["none", "nothing", "app"])
        self.assertEqual(ids("gesture-single-press")[:2], ["nothing", "app"])
        self.assertIn("flashlight", ids("button-power-double"))
        choices = {choice["action"]: choice for choice in self.bridge.choices("key-dex")}
        self.assertEqual(choices["none"]["label"], "Default action")
        self.assertTrue(choices["command"]["needsTarget"])
        self.assertFalse(choices["screenshot"]["needsTarget"])

    def test_defaults_are_shown(self):
        shown = self.bridge.shown
        self.assertEqual(shown["button-power-double"]["label"], "Do nothing")
        self.assertEqual(shown["key-dex"]["label"], "Default action")
        self.assertEqual(shown["gesture-swipe-up"]["action"], "nothing")
        self.assertNotIn("pen-dock-popup", shown)

    def test_a_plain_action_is_saved(self):
        changes = []
        self.bridge.changed.connect(lambda: changes.append(True))
        self.bridge.choose("button-volume-up-hold", "screenshot")
        self.assertEqual(self.settings.get_string("button-volume-up-hold"), "screenshot")
        self.assertEqual(self.bridge.shown["button-volume-up-hold"]["label"], "Take a screenshot")
        self.assertTrue(changes)

    def test_a_key_is_saved_with_its_chord(self):
        self.bridge.chooseWithTarget("gesture-double-press", "key", "29+30")
        self.assertEqual(self.settings.get_string("gesture-double-press"), "key")
        self.assertEqual(targets(self.settings), {"gesture-double-press": "29+30"})
        self.assertEqual(self.bridge.shown["gesture-double-press"]["label"], "Ctrl + A")

    def test_a_command_is_saved_trimmed(self):
        self.bridge.chooseWithTarget("key-fn-f3", "command", "  konsole -e htop ")
        self.assertEqual(targets(self.settings), {"key-fn-f3": "konsole -e htop"})
        shown = self.bridge.shown["key-fn-f3"]
        self.assertEqual((shown["action"], shown["label"]), ("command", "Run a command"))

    def test_nothing_is_saved_without_a_target(self):
        self.bridge.chooseWithTarget("key-fn-f3", "command", "   ")
        self.bridge.chooseWithTarget("key-fn-f3", "key", "not a chord")
        self.assertEqual(self.settings.get_string("key-fn-f3"), "none")
        self.assertEqual(targets(self.settings), {})

    def test_an_application_is_shown_by_its_name(self):
        dolphin = mock.Mock()
        dolphin.get_display_name.return_value = "Dolphin"
        dolphin.get_icon.return_value = Gio.ThemedIcon.new("system-file-manager")
        with mock.patch.object(GioUnix.DesktopAppInfo, "new", return_value=dolphin):
            self.bridge.chooseWithTarget("key-fn-f1", "app", "org.kde.dolphin.desktop")
        shown = self.bridge.shown["key-fn-f1"]
        self.assertEqual((shown["label"], shown["icon"]), ("Dolphin", "system-file-manager"))
        self.assertEqual(shown["target"], "org.kde.dolphin.desktop")

    def test_an_application_that_is_gone_is_shown_as_its_action(self):
        set_targets(self.settings, {"key-fn-f1": "gone.desktop"})
        self.settings.set_string("key-fn-f1", "app")
        self.assertEqual(self.bridge.shown["key-fn-f1"]["label"], "Open an application")

    def test_the_chooser_s_keyboard(self):
        rows = self.bridge.keyRows
        self.assertEqual(len(rows), 7)
        space = next(key for key in rows[5] if key["code"] == 57)
        self.assertEqual((space["label"], space["width"], space["modifier"]),
                         ("Space", 220, False))
        self.assertTrue(rows[5][0]["modifier"])
        self.assertEqual(self.bridge.chord([42, 29], 30), "29+42+30")
        self.assertEqual(self.bridge.splitChord("29+42+30"), {"modifiers": [29, 42], "key": 30})
        self.assertEqual(self.bridge.physicalKey(int(Qt.Key.Key_Shift), 50),
                         {"kind": "modifier", "code": 42})
        self.assertEqual(self.bridge.physicalKey(int(Qt.Key.Key_A), 0), {})


if __name__ == "__main__":
    unittest.main()
