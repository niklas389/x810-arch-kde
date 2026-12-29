# SPDX-License-Identifier: MIT
"""Fingerprint with fprintd's client played by the test.  No reader is asked
for anything: the one test that uses upstream's manager gives it a stand-in
for the client process."""
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest import mock

from tests.fake_tablet import FakeFingerprintManager, FakeTablet, application, wait_until

from galaxy_companion.fingerprint_state import FingerprintState

from galaxy_companion_kde import fingerprint_bridge
from galaxy_companion_kde.fingerprint_bridge import FingerprintBridge


class Operation(unittest.TestCase):
    def state(self, mode="enroll", finger="right-thumb", **changes):
        return {**FingerprintState(mode, finger).data, **changes}

    def test_starting(self):
        shown = fingerprint_bridge.operation(self.state(), True)
        self.assertEqual(shown["title"], "Preparing reader…")
        self.assertTrue(shown["feedback"].startswith("The system may ask for authorization."))
        self.assertTrue(shown["busy"] and shown["enrolling"] and shown["cancelEnabled"])
        self.assertEqual(shown["icon"], "fingerprint-symbolic")

    def test_enrolling_counts_real_readings(self):
        shown = fingerprint_bridge.operation(self.state(
            status="running", feedback="accepted", aggregates=True, contact_seen=True,
            coverage=40, accepted=6, retries=1), True)
        self.assertEqual(shown["title"], "Registering Fingerprint 3")
        self.assertEqual((shown["fraction"], shown["progressText"]), (0.4, "40%"))
        self.assertEqual(shown["samples"],
                         "6 valid readings · approximately 11 more · 1 retries")
        self.assertEqual(shown["feedbackTone"], "success")

    def test_enrolling_falls_back_to_fprintd_s_stages(self):
        shown = fingerprint_bridge.operation(self.state(
            status="running", feedback="retry", contact_seen=True, stages=9, retries=2), True)
        self.assertEqual((shown["fraction"], shown["progressText"]), (0.5, "50%"))
        self.assertEqual(shown["samples"], "9 of 18 processing stages · 2 retries")
        self.assertEqual(shown["feedbackTone"], "error")

    def test_results(self):
        def shown(status, **changes):
            return fingerprint_bridge.operation(
                self.state(mode="scan", finger=None, status=status, **changes), False)

        matched = shown("matched")
        self.assertEqual((matched["title"], matched["tone"], matched["icon"], matched["feedback"]),
                         ("Fingerprint recognized", "success", "emblem-ok-symbolic", ""))
        missed = shown("not-matched")
        self.assertEqual((missed["title"], missed["tone"], missed["icon"]),
                         ("Fingerprint not recognized", "error", "dialog-warning"))
        self.assertEqual(shown("timeout")["title"], "Cancelled")
        stopping = fingerprint_bridge.operation(self.state(status="stopping"), True)
        self.assertEqual((stopping["title"], stopping["cancelEnabled"]),
                         ("Stopping safely…", False))
        failed = shown("failed", error="AlreadyInUse")
        self.assertTrue(failed["feedback"].startswith("The reader is in use."))

    def test_errors(self):
        text = fingerprint_bridge.error_text
        self.assertEqual(text("NoSuchDevice"),
                         "fprintd found no fingerprint reader on this device.")
        self.assertIn("fprintd", text("ServiceUnknown"))
        self.assertTrue(text("PermissionDenied").startswith("Authorization was denied."))
        self.assertTrue(text(None).startswith("The reader could not complete the request."))


class Fingerprint(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.bridge = FingerprintBridge(manager=FakeFingerprintManager)
        self.manager = self.bridge._manager

    def list(self, *prints):
        self.bridge.refresh()
        self.manager.event(event="prints", prints=list(prints))
        self.manager.finish("listed")

    def test_before_the_list_arrives_nothing_can_be_started(self):
        self.bridge.refresh()
        saved = self.bridge.saved
        self.assertEqual((saved["loaded"], saved["canAdd"], saved["canTest"]),
                         (False, False, False))
        self.assertFalse(self.bridge.running)
        self.assertEqual(self.bridge.operation["title"], "Ready")

    def test_no_reader(self):
        self.bridge.refresh()
        self.manager.finish("failed", "NoSuchDevice")
        saved = self.bridge.saved
        self.assertEqual(saved["error"], "fprintd found no fingerprint reader on this device.")
        self.assertEqual((saved["loaded"], saved["canAdd"], saved["canTest"], saved["prints"]),
                         (False, False, False, []))
        self.assertFalse(saved["canDelete"])
        self.assertEqual(saved["description"], "")
        self.assertEqual(self.manager.started, [("list", None)])
        self.assertFalse(self.bridge.running)

    def test_no_fprintd(self):
        self.bridge.refresh()
        self.manager.finish("failed", "ServiceUnknown")
        self.assertEqual(self.bridge.saved["error"],
                         "The fingerprint service (fprintd) is not installed or could not be "
                         "started.")

    def test_a_reader_that_appears_later_clears_the_message(self):
        self.bridge.refresh()
        self.manager.finish("failed", "NoSuchDevice")
        self.list()
        saved = self.bridge.saved
        self.assertEqual((saved["error"], saved["loaded"], saved["canAdd"], saved["canTest"]),
                         ("", True, True, False))
        self.assertEqual(saved["description"], "0 of 10 fingerprints registered")

    def test_saved_fingers(self):
        self.list("left-thumb", "right-index-finger")
        saved = self.bridge.saved
        # No finger is named: the place among fprintd's ten names is the number.
        self.assertEqual([entry["label"] for entry in saved["prints"]],
                         ["Fingerprint 1", "Fingerprint 4"])
        self.assertEqual([entry["name"] for entry in saved["prints"]], ["", ""])
        self.assertTrue(saved["canAdd"] and saved["canTest"] and saved["canDelete"])

    def test_a_new_print_takes_the_lowest_free_number(self):
        self.list("right-index-finger", "right-thumb")
        self.bridge.add()
        self.assertEqual(self.manager.started[-1], ("enroll", "left-index-finger"))
        self.manager.event(event="ready", stages=18)
        self.assertEqual(self.bridge.operation["title"], "Registering Fingerprint 2")

    def test_all_ten_taken(self):
        self.list(*fingerprint_bridge.FINGERS)
        self.assertFalse(self.bridge.saved["canAdd"])
        self.bridge.add()
        self.assertEqual(self.manager.started, [("list", None)])

    def test_nothing_is_added_before_the_list_arrived(self):
        self.bridge.add()
        self.assertEqual(self.manager.started, [])

    def test_a_name_of_one_s_own(self):
        self.list("left-thumb", "right-thumb")
        self.bridge.rename("left-thumb", "  Thumb,   left ")
        saved = {entry["finger"]: entry for entry in self.bridge.saved["prints"]}
        self.assertEqual((saved["left-thumb"]["label"], saved["left-thumb"]["name"],
                          saved["left-thumb"]["defaultLabel"]),
                         ("Thumb, left", "Thumb, left", "Fingerprint 4"))
        self.assertEqual(saved["right-thumb"]["label"], "Fingerprint 3")
        # Kept for the next start, in the file and nowhere else.
        again = FingerprintBridge(manager=FakeFingerprintManager)
        again.refresh()
        again._manager.event(event="prints", prints=["left-thumb", "right-thumb"])
        again._manager.finish("listed")
        self.assertEqual([entry["label"] for entry in again.saved["prints"]],
                         ["Fingerprint 3", "Thumb, left"])
        # An empty name brings the number back.
        self.bridge.rename("left-thumb", " ")
        self.assertEqual(fingerprint_bridge.read_names(self.tablet.finger_names), {})

    def test_names_are_short_and_only_for_saved_prints(self):
        self.list("left-thumb")
        self.bridge.rename("left-thumb", "x" * 100)
        self.assertEqual(len(self.bridge.saved["prints"][0]["label"]), 40)
        self.bridge.rename("right-thumb", "not saved")
        self.bridge.rename("no-such-finger", "nor known")
        self.assertEqual(list(fingerprint_bridge.read_names(self.tablet.finger_names)),
                         ["left-thumb"])

    def test_a_deleted_print_takes_its_name_along(self):
        self.list("left-thumb", "right-thumb")
        self.bridge.rename("left-thumb", "Mine")
        self.bridge.remove("left-thumb")
        self.manager.event(event="result", status="deleted")
        self.manager.finish("deleted")
        self.manager.event(event="prints", prints=["right-thumb"])
        self.manager.finish("listed")
        self.assertEqual(fingerprint_bridge.read_names(self.tablet.finger_names), {})
        # The next print in that place is not called by the old name.
        self.tablet.finger_names.write_text('{"left-index-finger": "Old"}')
        bridge = FingerprintBridge(manager=FakeFingerprintManager)
        bridge.refresh()
        bridge._manager.event(event="prints", prints=["right-index-finger"])
        bridge._manager.finish("listed")
        bridge.add()
        bridge._manager.event(event="ready", stages=18)
        self.assertEqual(bridge.operation["title"], "Registering Fingerprint 2")

    def test_a_names_file_that_is_something_else(self):
        self.tablet.finger_names.parent.mkdir(parents=True, exist_ok=True)
        for text in ("", "[1, 2]", '{"left-thumb": 5, "big-toe": "x", "right-thumb": "  "}'):
            self.tablet.finger_names.write_text(text)
            self.assertEqual(fingerprint_bridge.read_names(self.tablet.finger_names), {}, text)

    def test_enrolling(self):
        self.list()
        self.bridge.add()
        self.assertEqual(self.manager.started[-1], ("enroll", "right-index-finger"))
        self.assertTrue(self.bridge.running)
        self.assertFalse(self.bridge.saved["canAdd"])
        self.manager.event(event="ready", stages=18)
        self.assertEqual(self.bridge.operation["title"], "Registering Fingerprint 1")
        self.manager.event(event="touch")
        self.manager.event(event="progress", result="enroll-stage-passed")
        self.assertEqual(self.bridge.operation["samples"],
                         "1 of 18 processing stages · 0 retries")
        self.manager.event(event="result", status="completed")
        self.manager.finish("completed")
        self.assertFalse(self.bridge.operation["busy"])
        self.assertEqual(self.bridge.operation["title"], "Fingerprint registered")
        # The list is read again, and the log names where the run was saved.
        self.assertEqual(self.manager.started[-1], ("list", None))
        self.assertEqual(self.bridge.log.splitlines()[-1], "/fake/fingerprint-tests/run.jsonl")
        self.assertIn("running · enroll-stage-passed · 0% · 0 · 0", self.bridge.log)

    def test_a_test_marks_the_finger_that_matched(self):
        self.list("left-thumb", "right-thumb")
        self.bridge.test()
        self.assertEqual(self.manager.started[-1], ("scan", None))
        self.manager.event(event="ready")
        self.manager.event(event="result", status="matched", finger="left-thumb")
        self.manager.finish("matched")
        self.manager.event(event="prints", prints=["left-thumb", "right-thumb"])
        self.manager.finish("listed")
        matched = {entry["finger"]: entry["matched"] for entry in self.bridge.saved["prints"]}
        self.assertEqual(matched, {"right-thumb": False, "left-thumb": True})
        self.bridge.test()
        self.assertFalse(any(entry["matched"] for entry in self.bridge.saved["prints"]))

    def test_deleting(self):
        self.list("left-thumb")
        self.bridge.remove("left-thumb")
        self.assertEqual(self.manager.started[-1], ("delete", "left-thumb"))
        self.manager.event(event="result", status="deleted")
        self.manager.finish("deleted")
        self.assertEqual(self.bridge.operation["title"], "Fingerprint deleted")

    def test_cancelling(self):
        self.list()
        self.bridge.add()
        self.manager.event(event="ready")
        self.bridge.cancel()
        self.assertEqual(self.manager.stopped, 1)
        self.assertEqual(self.bridge.operation["title"], "Stopping safely…")
        self.assertFalse(self.bridge.operation["cancelEnabled"])
        self.manager.finish("cancelled")
        self.assertFalse(self.bridge.running)
        self.assertEqual(self.bridge.operation["title"], "Cancelled")

    def test_one_operation_at_a_time(self):
        self.list()
        self.bridge.add()
        self.bridge.test()
        self.bridge.add()
        self.bridge.refresh()
        self.assertEqual(self.manager.started,
                         [("list", None), ("enroll", "right-index-finger")])


class UpstreamManager(unittest.TestCase):
    """Upstream's FingerprintManager under Qt's event loop, its client
    process replaced by a script that reports what fprintd says on a device
    without a reader."""

    def test_no_reader_reaches_the_page(self):
        application()
        with tempfile.TemporaryDirectory() as directory, FakeTablet():
            client = Path(directory) / "client"
            client.write_text(
                "#!/bin/sh\n"
                """echo '{"event": "result", "status": "failed", "error": "NoSuchDevice"}'\n""")
            client.chmod(client.stat().st_mode | stat.S_IXUSR)
            bridge = FingerprintBridge()
            with mock.patch.object(sys, "executable", str(client)):
                bridge.refresh()
            self.assertTrue(wait_until(lambda: bridge.saved["error"]))
        self.assertEqual(bridge.saved["error"],
                         "fprintd found no fingerprint reader on this device.")
        self.assertFalse(bridge.saved["canAdd"])


if __name__ == "__main__":
    unittest.main()
