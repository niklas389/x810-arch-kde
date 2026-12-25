# SPDX-License-Identifier: MIT
"""Dualboot against stand-ins only: no helper of the tablet is ever run."""
import copy
from pathlib import Path
import shutil
import stat
import tempfile
import unittest
from unittest import mock

from tests.fake_tablet import BOOT_STATUS, FakeBoot, FakeTablet, application, settle, wait_until

from galaxy_companion import boot_sets

from galaxy_companion_kde import dualboot_bridge
from galaxy_companion_kde.dualboot_bridge import DualbootBridge
from galaxy_companion_kde.helper import Refused


class View(unittest.TestCase):
    def status(self, **changes):
        return {**copy.deepcopy(BOOT_STATUS), **changes}

    def test_running_system_first(self):
        view = dualboot_bridge.view(self.status())
        self.assertEqual(view["face"], "content")
        linux, android = view["rows"]
        self.assertEqual(linux, {"title": "Arch Linux", "icon": "computer-symbolic",
                                 "running": True, "actions": [], "subtitle": "In use now"})
        self.assertEqual(android["subtitle"], "Ready to boot.")
        self.assertEqual(android["icon"], "phone-symbolic")
        self.assertEqual(android["actions"], [
            {"label": "On next restart", "set": "android", "reboot": False, "suggested": False},
            {"label": "Restart now", "set": "android", "reboot": True, "suggested": True}])

    def test_the_other_system_written_for_the_next_restart(self):
        linux, android = dualboot_bridge.view(self.status(current="android"))["rows"]
        self.assertEqual(linux["subtitle"], "In use now. One UI starts on the next restart.")
        self.assertEqual(linux["actions"], [
            {"label": "Keep this system", "set": "arch", "reboot": False, "suggested": False}])
        self.assertEqual(android["subtitle"], "Starts on the next restart.")
        self.assertEqual([action["label"] for action in android["actions"]], ["Restart now"])

    def test_images_that_are_not_saved(self):
        rows = dualboot_bridge.view(self.status(current=None))["rows"]
        self.assertEqual(rows[0]["title"], "Unknown system")
        self.assertEqual(rows[0]["actions"], [])
        self.assertEqual(len(rows), 3)

    def test_an_incomplete_system_cannot_be_started(self):
        status = self.status()
        status["sets"][0]["complete"] = False
        android = dualboot_bridge.view(status)["rows"][1]
        self.assertEqual(android["subtitle"], "Its images are missing or the wrong size.")
        self.assertEqual(android["actions"], [])

    def test_one_system_is_not_a_dual_boot(self):
        status = self.status()
        del status["sets"][0]
        self.assertEqual(dualboot_bridge.view(status)["face"], "empty")

    def test_a_reading_that_failed(self):
        view = dualboot_bridge.view({"current": None, "sets": [], "error": "not authorized"})
        self.assertEqual(view["face"], "content")
        self.assertEqual((view["rows"][0]["title"], view["rows"][0]["subtitle"]),
                         ("Could not read the system", "not authorized"))

    def test_storage(self):
        storage = dualboot_bridge.view(self.status())["storage"]
        self.assertEqual([segment["kind"] for segment in storage["segments"]],
                         ["used", "free", "android"])
        self.assertAlmostEqual(sum(segment["fraction"] for segment in storage["segments"]), 1.0)
        self.assertAlmostEqual(storage["segments"][2]["fraction"], 0.75)
        self.assertEqual(storage["legend"], [
            {"kind": "used", "title": "Linux", "detail": "40.0 GB of 128 GB used"},
            {"kind": "android", "title": "Android", "detail": "384 GB"}])
        self.assertIsNone(dualboot_bridge.storage({}))


class Dualboot(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.boot = FakeBoot()
        self.bridge = DualbootBridge(boot=self.boot, privileged=self.tablet.privileged)
        self.failures = []
        self.bridge.failed.connect(self.failures.append)

    def test_features(self):
        features = self.bridge.features
        self.assertIn("(boot, init_boot, vendor_boot, dtbo)", features["systemsDescription"])
        self.assertEqual([row["mode"] for row in features["rebootModes"]],
                         ["recovery", "download"])
        self.assertTrue(features["noask"] and features["factoryReset"])

    def test_no_factory_reset_without_the_first_time_setup(self):
        """The helper would only refuse (Plasma has no gnome-initial-setup)."""
        self.tablet.reset_setup.unlink()
        bridge = DualbootBridge(boot=self.boot, privileged=self.tablet.privileged)
        self.assertFalse(bridge.features["factoryReset"])
        self.assertTrue(bridge.features["noask"])

    def test_nothing_is_read_or_run_until_asked(self):
        settle()
        self.assertEqual(self.boot.calls, [])
        self.assertEqual(self.tablet.helper_runs, [])
        self.assertEqual(self.bridge.view["rows"][0]["title"], "Reading…")
        self.assertFalse(self.bridge.noask["known"])

    def test_reading(self):
        self.bridge.refresh()
        self.bridge.refresh()  # one reading at a time
        settle()
        self.assertEqual(self.boot.calls, [("status",)])
        self.assertEqual([row["title"] for row in self.bridge.view["rows"]],
                         ["Arch Linux", "One UI"])
        self.assertEqual(self.bridge.noask, {"known": True, "enabled": False, "busy": False})

    def test_restart_now_writes_and_stays_busy(self):
        self.bridge.switchTo("android", True)
        self.assertTrue(self.bridge.busy)
        self.assertEqual(self.bridge.progress, "Writing the boot partitions…")
        self.bridge.switchTo("android", True)  # a second tap does nothing
        settle()
        self.assertEqual(self.boot.calls, [("switch", "android", True)])
        self.assertEqual(self.bridge.progress, "The boot partitions are written.")
        self.assertTrue(self.bridge.busy)  # the device is restarting

    def test_on_next_restart_writes_and_reads_again(self):
        self.bridge.switchTo("android", False)
        self.assertTrue(wait_until(lambda: len(self.boot.calls) == 2))
        self.assertEqual(self.boot.calls, [("switch", "android", False), ("status",)])
        self.assertTrue(wait_until(lambda: len(self.bridge.view["rows"]) == 2))
        self.assertFalse(self.bridge.busy)
        self.assertEqual(self.bridge.view["rows"][1]["subtitle"], "Starts on the next restart.")

    def test_a_failed_switch_keeps_the_helper_s_reason(self):
        self.boot.switch_ok = False
        self.boot.switch_events = [
            {"kind": "error", "code": "write-failed", "part": "boot", "detail": "I/O error"}]
        self.bridge.switchTo("android", True)
        self.assertTrue(wait_until(lambda: not self.bridge.busy))
        self.assertEqual(self.bridge.progress, (
            "Could not write boot: I/O error\n"
            "It did not finish. Nothing was restarted; check the message above."))

    def test_a_dismissed_prompt_is_the_helper_s_own_words(self):
        self.boot.switch_ok = False
        self.boot.switch_events = [{"kind": "error", "message": "Request dismissed"}]
        self.bridge.switchTo("android", True)
        self.assertTrue(wait_until(lambda: not self.bridge.busy))
        self.assertTrue(self.bridge.progress.startswith("Request dismissed\n"))

    def test_the_password_switch_shows_what_was_read_back(self):
        self.bridge.setNoask(True)  # not read yet: nothing to change
        self.assertEqual(self.boot.calls, [])
        self.bridge.refresh()
        settle()
        self.bridge.setNoask(True)
        self.assertEqual(self.bridge.noask, {"known": True, "enabled": True, "busy": True})
        settle()
        self.assertEqual(self.bridge.noask, {"known": True, "enabled": True, "busy": False})
        self.boot.noask_refused = True
        self.bridge.setNoask(False)
        settle()
        self.assertEqual(self.bridge.noask, {"known": True, "enabled": True, "busy": False})

    def test_restart_into_recovery(self):
        self.bridge.rebootInto("recovery")
        self.assertTrue(self.bridge.busy)
        settle()
        self.assertEqual(self.boot.calls, [("reboot", "recovery")])
        self.assertEqual(self.bridge.progress, "")

    def test_a_restart_that_failed_says_why(self):
        self.boot.reboot_result = (False, "this kernel has no download mode")
        self.bridge.rebootInto("download")
        settle()
        self.assertFalse(self.bridge.busy)
        self.assertEqual(self.bridge.progress, "this kernel has no download mode")

    def test_factory_reset_schedules_through_the_helper(self):
        self.bridge.factoryReset()
        settle()
        self.assertEqual(self.tablet.helper_runs, [["factory-reset", "schedule"]])
        self.assertEqual(self.failures, [])

    def test_factory_reset_refused_by_the_helper(self):
        self.tablet.helper_failure = "GNOME Initial Setup is not installed"
        self.bridge.factoryReset()
        settle()
        self.assertEqual(self.failures, [
            "The data could not be erased: GNOME Initial Setup is not installed"])

    def test_a_dismissed_factory_reset_says_nothing(self):
        self.tablet.helper_failure = Refused("not authorized")
        self.bridge.factoryReset()
        settle()
        self.assertEqual(self.failures, [])


class UpstreamReader(unittest.TestCase):
    """Upstream's own boot_sets.read_status under Qt's event loop, with
    pkexec replaced by a script that prints a status and runs nothing."""

    def test_status_arrives_on_the_gui_thread(self):
        application()
        with tempfile.TemporaryDirectory() as directory, FakeTablet():
            pkexec = Path(directory) / "pkexec"
            pkexec.write_text("#!/bin/sh\ncat <<'END'\n"
                              '{"current": "arch", "running": "arch", "noask": true, "sets": []}\n'
                              "END\n")
            pkexec.chmod(pkexec.stat().st_mode | stat.S_IXUSR)
            # First in the path: the machine's own pkexec is never reached.
            with mock.patch.dict("os.environ", {"PATH": f"{directory}:/usr/bin:/bin"}):
                self.assertEqual(shutil.which("pkexec"), str(pkexec))
                bridge = DualbootBridge(boot=boot_sets)
                bridge.refresh()
                self.assertTrue(wait_until(lambda: bridge.noask["known"]))
        self.assertTrue(bridge.noask["enabled"])
        self.assertEqual(bridge.view["face"], "empty")


if __name__ == "__main__":
    unittest.main()
