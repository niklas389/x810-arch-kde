# SPDX-License-Identifier: MIT
import unittest

from tests.fake_tablet import FakeTablet, application, pause, wait_for, wait_until

from galaxy_companion_kde.developer_bridge import DeveloperBridge


class Developer(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.bridge = DeveloperBridge(privileged=self.tablet.privileged)
        self.failures = []
        self.bridge.changeFailed.connect(self.failures.append)
        self.bridge.readFailed.connect(self.failures.append)

    def read(self):
        self.bridge.refresh()
        # The reading is shown from the event loop, so this cannot miss it.
        self.assertTrue(wait_for(self.bridge.stateChanged))
        return self.bridge.state

    def test_features(self):
        features = self.bridge.features
        self.assertTrue(features["debugging"] and features["usbSupported"] and features["sleep"])
        self.assertIn("on port 5555", features["wirelessBody"])

    def test_everything_off(self):
        self.assertEqual(self.read(), {
            "usb": False, "wireless": False, "approved": "2 computers always allowed",
            "addresses": "Not connected", "daemon": "Off",
            "deepSleep": False, "sleepInUse": "Light sleep"})

    def test_turning_debugging_on_runs_the_helper(self):
        self.bridge.setDebugging(True, True)
        self.assertTrue(self.bridge.busy)
        self.assertEqual(self.tablet.helper_runs, [["adb", "set", "1", "1"]])
        self.assertTrue(wait_until(lambda: self.bridge.state["usb"]))
        self.assertFalse(self.bridge.busy)
        state = self.bridge.state
        self.assertEqual((state["wireless"], state["addresses"], state["daemon"]),
                         (True, "192.168.1.20:5555", "Running"))
        self.assertEqual(self.failures, [])

    def test_a_daemon_that_did_not_start_is_said(self):
        self.tablet.adbd_active = False
        self.bridge.setDebugging(True, False)
        self.assertTrue(wait_until(lambda: self.bridge.state["usb"]))
        self.assertEqual(self.bridge.state["daemon"], "Not running")

    def test_a_refusal_changes_nothing_and_is_said(self):
        self.tablet.helper_failure = "not authorized"
        self.bridge.setDebugging(True, False)
        self.assertTrue(wait_until(lambda: not self.bridge.busy))
        self.assertEqual(self.failures, ["Debugging could not be changed: not authorized"])
        pause(200)  # the reading that follows
        self.assertFalse(self.bridge.state["usb"])

    def test_revoking_forgets_the_computers_and_restarts_the_daemon(self):
        self.bridge.revoke()
        self.assertEqual(self.tablet.adb_keys.read_text(), "")
        self.assertEqual(self.tablet.helper_runs, [["adb", "restart"]])
        self.assertTrue(wait_until(
            lambda: self.bridge.state["approved"] == "No computer is always allowed"))

    def test_one_computer(self):
        self.tablet.adb_keys.write_text("key-one laptop\n")
        self.assertEqual(self.read()["approved"], "1 computer always allowed")

    def test_deep_sleep(self):
        self.bridge.setDeepSleep(True)
        self.assertEqual(self.tablet.helper_runs, [["sleep-mode", "set", "deep"]])
        self.assertTrue(wait_until(lambda: self.bridge.state["deepSleep"]))
        self.tablet.write("power", {"mem_sleep": "s2idle [deep]"})
        self.assertEqual(self.read()["sleepInUse"], "Deep sleep")
        self.tablet.helper_runs.clear()
        self.bridge.setDeepSleep(False)
        self.assertEqual(self.tablet.helper_runs, [["sleep-mode", "set", "light"]])
        self.assertTrue(wait_until(lambda: not self.bridge.state["deepSleep"]))

    def test_deep_sleep_refused(self):
        self.tablet.helper_failure = "not authorized"
        self.bridge.setDeepSleep(True)
        self.assertTrue(wait_until(lambda: self.failures))
        self.assertEqual(self.failures, ["Sleep mode could not be changed: not authorized"])


if __name__ == "__main__":
    unittest.main()
