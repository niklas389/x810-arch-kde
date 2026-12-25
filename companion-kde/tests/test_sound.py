# SPDX-License-Identifier: MIT
import json
import unittest

from tests.fake_tablet import FakeTablet, application, wait_for

from galaxy_companion import equalizer

from galaxy_companion_kde import speaker_protection_bridge
from galaxy_companion_kde.sound_bridge import SoundBridge


class Equalizer(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.applied = []
        self.pw_cli = True
        self.bridge = SoundBridge(applier=self.apply)

    def apply(self, gains):
        self.applied.append(tuple(gains))
        return self.pw_cli

    def saved(self):
        return json.loads(self.tablet.equalizer_file.read_text())

    def test_starts_balanced(self):
        self.assertEqual(self.bridge.preset, "balanced")
        self.assertEqual(self.bridge.gains, [0.0] * 8)
        self.assertEqual([preset["key"] for preset in self.bridge.presets],
                         list(equalizer.CHOICES))
        self.assertEqual([band["label"] for band in self.bridge.bands],
                         ["125", "250", "500", "1k", "2k", "4k", "8k", "16k"])

    def test_preset_is_saved_and_applied_at_once(self):
        self.bridge.selectPreset("bass-boost")
        gains = [6.0, 4.0, 1.5, 0.0, 0.0, 0.0, 0.0, 0.0]
        self.assertEqual(self.saved(), {"preset": "bass-boost", "gains": gains,
                                        "custom": [0.0] * 8})
        self.assertEqual(self.applied, [tuple(gains)])
        # Exactly the file upstream's own module writes.
        settings = equalizer.Settings("bass-boost")
        self.assertEqual(self.tablet.equalizer_file.read_text(),
                         json.dumps(settings.to_json(), indent=1) + "\n")

    def test_moving_a_band_switches_to_custom_from_what_was_playing(self):
        self.bridge.selectPreset("bass-boost")
        self.bridge.setBand(7, 3.5)
        self.bridge.setBand(6, 99)
        self.assertEqual(self.bridge.preset, "custom")
        self.assertEqual(self.bridge.gains, [6.0, 4.0, 1.5, 0.0, 0.0, 0.0, 6.0, 3.5])
        # A drag is committed once per interval, not once per step.
        self.assertEqual(len(self.applied), 1)
        self.assertTrue(wait_for(self.bridge._commit_timer.timeout))
        self.assertEqual(len(self.applied), 2)
        self.assertEqual(self.saved()["preset"], "custom")
        self.assertEqual(self.saved()["gains"], self.bridge.gains)
        self.assertEqual(self.saved()["custom"], self.bridge.gains)

    def test_custom_is_kept_across_presets(self):
        self.bridge.setBand(0, -4)
        self.bridge.selectPreset("clear")
        self.bridge.selectPreset("custom")
        self.assertEqual(self.bridge.gains[0], -4.0)

    def test_reload_shows_a_choice_saved_elsewhere(self):
        equalizer.save(equalizer.Settings("dynamic"))
        self.bridge.reload()
        self.assertEqual(self.bridge.preset, "dynamic")

    def test_save_failure_reaches_the_user(self):
        self.tablet.equalizer_file.parent.parent.mkdir(parents=True)
        self.tablet.equalizer_file.parent.write_text("in the way")
        failures = []
        self.bridge.saveFailed.connect(failures.append)
        self.bridge.selectPreset("smooth")
        self.assertEqual(len(failures), 1)
        self.assertEqual(len(self.applied), 1)

    def test_missing_pw_cli_is_reported(self):
        self.assertTrue(self.bridge.appliesLive)
        self.pw_cli = False
        self.bridge.selectPreset("smooth")
        self.assertFalse(self.bridge.appliesLive)


class SpeakerProtection(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)

    def test_working(self):
        shown = speaker_protection_bridge.report(*speaker_protection_bridge.read())
        self.assertEqual(shown["label"], "Working")
        self.assertEqual(shown["subtitle"], "Applied on all four speakers")
        self.assertEqual(shown["speakers"][0], {
            "title": "Rear left speaker", "value": "Applied",
            "subtitle": "Resistance code 5000"})
        self.assertEqual(len(shown["speakers"]), 4)

    def test_default_calibration(self):
        live = {"Rear Left": {"set_status": 1, "r_selected": None}}
        shown = speaker_protection_bridge.report({"state": "active"}, live)
        self.assertEqual(shown["label"], "Not applied")
        self.assertIn("Rear Left", shown["subtitle"])
        self.assertEqual([row["value"] for row in shown["speakers"]],
                         ["Default", "Unknown", "Unknown", "Unknown"])

    def test_service_has_not_run(self):
        shown = speaker_protection_bridge.report(None, {})
        self.assertEqual(shown, {"label": "Not running", "speakers": [],
                                 "subtitle": "the speaker protection service has not run"})

    def test_bridge_reads_off_the_gui_thread(self):
        bridge = speaker_protection_bridge.SpeakerProtectionBridge()
        bridge.active = True
        self.addCleanup(setattr, bridge, "active", False)
        self.assertTrue(wait_for(bridge.reportChanged))
        self.assertEqual(bridge.report["label"], "Working")


if __name__ == "__main__":
    unittest.main()
