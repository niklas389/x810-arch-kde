# SPDX-License-Identifier: MIT
"""Encryption against stand-ins only: the machine's own pkexec, command and
session bus are never reached."""
import ast
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest import mock

from gi.repository import Gio, GLib

from tests.fake_tablet import FakeEncryption, FakeTablet, application, settle, wait_until

from galaxy_companion_kde import encryption_bridge, restart
from galaxy_companion_kde.encryption_bridge import EncryptionBridge
from galaxy_companion_kde.helper import Refused

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT.parent / "packages/linux-gts9p/gts9p-encryption"


def shown(**values):
    return encryption_bridge.view(FakeEncryption(**values).values)


def rows(view):
    return {row["title"]: row["value"] for row in view["rows"]}


def commands(view):
    return [row["command"] for row in view["commands"]]


class Parse(unittest.TestCase):
    def test_a_value_may_hold_an_equals_sign(self):
        text = FakeEncryption(encrypt_failed="a=b").text()
        self.assertEqual(encryption_bridge.parse(text)["encrypt_failed"], "a=b")

    def test_new_keys_are_no_problem(self):
        self.assertEqual(encryption_bridge.parse(FakeEncryption().text() + "new=1\n")["new"], "1")

    def test_what_it_does_not_know_it_does_not_guess(self):
        for text in ("", "The root partition (linuxroot) is not encrypted.\n",
                     FakeEncryption(format="2").text(), "format=1\nencrypted=no\n"):
            with self.assertRaises(ValueError):
                encryption_bridge.parse(text)


class View(unittest.TestCase):
    def test_not_encrypted(self):
        view = shown(**FakeEncryption.PLAIN)
        self.assertEqual(rows(view), {"Tablet": "Not encrypted",
                                      "At the next start": "Nothing asked for"})
        self.assertTrue(view["canAskEncrypt"])
        self.assertFalse(view["canAskPin"] or view["recoveryMissing"] or view["encrypted"])
        self.assertEqual(view["partition"], "linuxroot")
        self.assertEqual(commands(view), ["sudo gts9p-encryption encrypt"])

    def test_not_encrypted_after_a_try_that_failed(self):
        view = shown(**FakeEncryption.PLAIN, encrypt_failed="e2fsck found something (status 4)")
        self.assertEqual(view["encryptProblem"], "e2fsck found something (status 4)")
        self.assertTrue(view["canAskEncrypt"])

    def test_encrypting_asked_for(self):
        view = shown(**{**FakeEncryption.PLAIN, "request_encrypt": "yes"})
        self.assertTrue(view["encryptAsked"])
        self.assertFalse(view["canAskEncrypt"])
        self.assertEqual(rows(view)["At the next start"], "Encrypt the tablet")

    def test_everything_in_place(self):
        view = shown()
        self.assertEqual(rows(view), {
            "Tablet": "Encrypted", "Encrypted and decrypted by": "The storage controller's engine",
            "Boot PIN": "Set", "Recovery key": "There is one",
            "Copy of the header": "Made, of the header as it is now",
            "At the next start": "Nothing asked for"})
        self.assertTrue(view["pinSet"] and view["canAskPin"])
        self.assertFalse(view["canAskEncrypt"] or view["recoveryMissing"])
        self.assertEqual(commands(view), [
            "sudo systemd-cryptenroll --recovery-key /dev/disk/by-partlabel/linuxroot",
            "sudo gts9p-encryption pin-off", "sudo gts9p-encryption header-backup FILE"])

    def test_without_a_pin(self):
        view = shown(boot_pin="no")
        self.assertEqual(rows(view)["Boot PIN"], "None")
        self.assertTrue(view["canAskPin"])
        self.assertFalse(view["pinSet"])
        self.assertNotIn("sudo gts9p-encryption pin-off", commands(view))

    def test_no_pin_without_a_recovery_key_that_opens(self):
        for recovery in ("no", "broken"):
            view = shown(recovery_key=recovery, boot_pin="no")
            self.assertTrue(view["recoveryMissing"])
            self.assertFalse(view["canAskPin"])
            self.assertIn("There is no recovery key", view["pinNote"])
            self.assertTrue(rows(view)["Recovery key"].startswith("MISSING"))

    def test_the_layout_that_the_engine_does_not_serve(self):
        view = shown(opened="dm-crypt", sector_size="4096")
        self.assertEqual(rows(view)["Encrypted and decrypted by"], "The processors (dm-crypt)")
        engine = next(row for row in view["commands"] if row["command"].endswith(" engine"))
        self.assertIn("PIN has to be taken off first", engine["text"])
        self.assertNotIn("sudo gts9p-encryption engine", commands(shown(opened="dm-crypt")))

    def test_header_copies(self):
        self.assertEqual(rows(shown(header_copy="outdated"))["Copy of the header"],
                         "Outdated: the header has changed since")
        self.assertEqual(rows(shown(header_copy="none"))["Copy of the header"],
                         "None was made on this tablet")

    def test_a_pin_asked_for(self):
        view = shown(request_pin="yes")
        self.assertTrue(view["pinAsked"])
        self.assertFalse(view["canAskPin"])
        self.assertEqual(rows(view)["At the next start"], "Ask for a new boot PIN")

    def test_what_came_of_the_last_request(self):
        view = shown(pin_result="set")
        self.assertEqual(rows(view)["Last request for a PIN"], "The PIN was set")
        self.assertEqual(view["pinProblem"], "")
        view = shown(pin_result="not set: no PIN was given")
        self.assertEqual(rows(view)["Last request for a PIN"], "The PIN was not set")
        self.assertEqual(view["pinProblem"], "The PIN was not set: no PIN was given.")

    def test_still_being_encrypted(self):
        view = shown(encrypting="yes", boot_pin="no")
        self.assertEqual(rows(view)["Tablet"], "Begun, goes on at the next start")
        self.assertFalse(view["canAskPin"])

    def test_a_reading_that_failed_offers_nothing(self):
        view = encryption_bridge.view({"error": "not authorized"})
        self.assertEqual(view, {**encryption_bridge.UNREAD, "error": "not authorized"})
        self.assertEqual(set(view), set(shown()))


class Bridge(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.failures, self.asked = [], []

    def bridge(self, **values):
        self.side = FakeEncryption(**values)
        bridge = EncryptionBridge(privileged=self.side.privileged, read=self.side.read,
                                  restart=self.side.restart)
        bridge.changeFailed.connect(self.failures.append)
        bridge.asked.connect(lambda: self.asked.append(True))
        bridge.refresh()
        self.assertTrue(wait_until(lambda: bridge.state["loaded"]))
        return bridge

    def requests(self):
        for program, *_rest in self.side.requests:
            self.assertEqual(program, encryption_bridge.REQUEST_HELPER)
        return [tuple(rest) for _program, *rest in self.side.requests]

    def test_nothing_is_read_until_the_page_shows(self):
        side = FakeEncryption()
        bridge = EncryptionBridge(privileged=side.privileged, read=side.read, restart=side.restart)
        settle()
        self.assertEqual((side.reads, side.requests), (0, []))
        self.assertFalse(bridge.state["loaded"])
        bridge.active = True
        self.assertTrue(wait_until(lambda: bridge.state["loaded"]))
        bridge.active = False

    def test_asking_for_a_pin(self):
        bridge = self.bridge()
        bridge.requestPin()
        self.assertTrue(bridge.busy)
        bridge.requestPin()  # a second tap does nothing
        self.assertTrue(wait_until(lambda: bridge.state["pinAsked"]))
        self.assertFalse(bridge.busy)
        self.assertEqual(self.requests(), [("request-pin", None)])
        self.assertEqual((self.asked, self.failures), ([True], []))

    def test_taking_the_request_back(self):
        bridge = self.bridge(request_pin="yes")
        bridge.cancelRequests()
        self.assertTrue(wait_until(lambda: not bridge.state["pinAsked"]))
        self.assertEqual(self.requests(), [("cancel", None)])
        self.assertEqual((self.asked, self.failures), ([], []))

    def test_encrypting_passes_on_what_was_typed(self):
        """gts9p-encryption judges the name; the bridge neither fills it in
        nor mends it."""
        bridge = self.bridge(**FakeEncryption.PLAIN)
        self.side.refusal = "gts9p-encryption: not asked for"
        bridge.requestEncrypt("Linuxroot ")
        self.assertTrue(wait_until(lambda: self.failures))
        self.assertEqual(self.requests(), [("request-encrypt", "Linuxroot \n")])
        self.assertEqual(self.failures, ["Encrypting was not asked for: not asked for"])
        self.assertEqual(self.asked, [])
        self.side.refusal = None
        bridge.requestEncrypt("linuxroot")
        self.assertTrue(wait_until(lambda: bridge.state["encryptAsked"]))
        self.assertEqual(self.requests()[-1], ("request-encrypt", "linuxroot\n"))
        self.assertEqual(self.asked, [True])

    def test_polkit_says_no(self):
        bridge = self.bridge()
        self.side.refusal = Refused("Error executing command as another user: Not authorized")
        bridge.requestPin()
        self.assertTrue(wait_until(lambda: self.failures))
        self.assertEqual(self.failures, ["No PIN was asked for: not authorized"])
        self.assertFalse(bridge.busy or bridge.state["pinAsked"])
        self.assertEqual(self.asked, [])

    def test_a_change_during_a_reading_is_read_again(self):
        bridge = self.bridge()
        bridge.refresh()     # out while the request is made
        bridge.requestPin()
        self.assertTrue(wait_until(lambda: bridge.state["pinAsked"]))

    def test_the_same_state_again_is_not_announced(self):
        bridge = self.bridge()
        changes = []
        bridge.stateChanged.connect(lambda: changes.append(True))
        bridge.refresh()
        self.assertTrue(wait_until(lambda: self.side.reads == 2))
        settle()
        self.assertEqual(changes, [])

    def test_the_restart_is_plasma_s(self):
        bridge = self.bridge()
        bridge.restart()
        self.assertEqual((self.side.restarts, self.failures), (1, []))
        self.side.restart_failure = "no such name"
        bridge.restart()
        self.assertEqual(self.failures, ["Plasma did not show its restart screen: no such name"])
        self.assertEqual(self.side.requests, [])  # nothing privileged


class Reading(unittest.TestCase):
    """read_state() with pkexec replaced by a script."""

    def setUp(self):
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)

    def read(self, script, helper=True):
        if helper:
            Path(encryption_bridge.STATE_HELPER).touch()
        with tempfile.TemporaryDirectory() as directory:
            pkexec = Path(directory) / "pkexec"
            pkexec.write_text(f"#!/bin/sh\n{script}\n")
            pkexec.chmod(pkexec.stat().st_mode | stat.S_IXUSR)
            # First in the path: the machine's own pkexec is never reached.
            with mock.patch.dict("os.environ", {"PATH": f"{directory}:/usr/bin:/bin"}):
                self.assertEqual(shutil.which("pkexec"), str(pkexec))
                return encryption_bridge.read_state()

    def test_the_reading_program_without_an_argument(self):
        text = FakeEncryption().text()
        values = self.read(f"cat <<'END'\n{text}asked={'$'}#:$1\nEND")
        self.assertEqual(values["encrypted"], "yes")
        asked = self.read('echo "$#:$1" >&2; exit 1')
        self.assertEqual(asked, {"error": f"1:{encryption_bridge.STATE_HELPER}"})

    def test_refused_by_polkit(self):
        self.assertEqual(self.read("echo Not authorized >&2; exit 127"),
                         {"error": "Not authorized"})
        self.assertEqual(self.read("exit 126"), {"error": "not authorized"})

    def test_the_command_s_own_words(self):
        self.assertEqual(self.read("echo gts9p-encryption: there is no partition >&2; exit 1"),
                         {"error": "gts9p-encryption: there is no partition"})

    def test_no_helper_installed(self):
        """An older linux-gts9p has the command and not the helper."""
        error = self.read("echo never run; exit 0", helper=False)["error"]
        self.assertIn("is not installed", error)

    def test_an_answer_that_is_none(self):
        self.assertIn("format", self.read("echo hello")["error"])


class Restart(unittest.TestCase):
    def test_it_asks_plasma_s_restart_screen(self):
        calls, results = [], []

        class Bus:
            def __init__(self, error=None):
                self.error = error

            def call(self, *arguments):
                calls.append(arguments[:4])
                arguments[-1](self, None)

            def call_finish(self, _result):
                if self.error is not None:
                    raise self.error

        # Never the session bus of whoever runs the tests.
        with mock.patch.object(Gio, "bus_get_sync", lambda *_args: Bus()):
            restart.show_restart_screen(results.append)
        with mock.patch.object(Gio, "bus_get_sync", lambda *_args: Bus(GLib.Error("no Plasma"))):
            restart.show_restart_screen(results.append)
        self.assertEqual(calls, [("org.kde.LogoutPrompt", "/LogoutPrompt", "org.kde.LogoutPrompt",
                                  "promptReboot")] * 2)
        self.assertEqual(results, [None, "no Plasma"])


@unittest.skipUnless(TOOL.is_file() and shutil.which("cryptsetup"), "no checkout or no cryptsetup")
class Tool(unittest.TestCase):
    """What the page reads is what gts9p-encryption of this checkout prints
    (here for a file; its own cases are in packages/linux-gts9p/test-encryption)."""

    def test_the_format(self):
        with tempfile.TemporaryDirectory() as directory:
            part = Path(directory) / "part"
            part.write_bytes(bytes(1 << 20))
            run = subprocess.run([str(TOOL), "state"], capture_output=True, text=True, check=True,
                                 env={"PATH": "/usr/bin", "GTS9P_STATE": directory,
                                      "GTS9P_ROOT_PART": str(part), "GTS9P_MAPPING": ""})
        values = encryption_bridge.parse(run.stdout)
        self.assertEqual(set(values), set(FakeEncryption().values))
        self.assertEqual({**values, "device": ""},
                         {**FakeEncryption(**FakeEncryption.PLAIN).values, "device": ""})


class NoSecrets(unittest.TestCase):
    """The page and its bridge have no way for a PIN, a passphrase or a
    recovery key.  tests/test_shell.py looks at the loaded page as well."""

    INPUTS = re.compile(r"\b(?:\w+\.)?(TextField|TextArea|TextInput|TextEdit|SearchField|SpinBox|"
                        r"PasswordField|FormTextFieldDelegate|FormTextAreaDelegate|"
                        r"FormPasswordFieldDelegate|FormSpinBoxDelegate|ComboBox)\s*\{")

    def page(self, name):
        text = (ROOT / "qml" / name).read_text()
        return re.sub(r"//[^\n]*", "", text)

    def test_one_field_and_it_is_the_partition_s_name(self):
        page = self.page("EncryptionPage.qml")
        self.assertEqual(self.INPUTS.findall(page), ["TextField"])
        self.assertRegex(page, r"QQC2\.TextField \{\s*id: partitionName\b")
        # The parts it is built from: only a text that cannot be changed.
        self.assertEqual(self.INPUTS.findall(self.page("CommandText.qml")), ["TextArea"])
        self.assertIn("readOnly: true", self.page("CommandText.qml"))
        for part in ("ConfirmDialog.qml", "ValueDelegate.qml"):
            self.assertEqual(self.INPUTS.findall(self.page(part)), [], part)

    def test_nothing_hides_what_is_typed_or_reads_the_clipboard(self):
        for name in ("EncryptionPage.qml", "CommandText.qml"):
            self.assertNotRegex(self.page(name), r"(?i)echoMode|password|\bpaste|clipboard", name)

    def test_the_field_goes_to_the_one_request(self):
        uses = re.findall(r"[^\n]*partitionName\.[^\n]*", self.page("EncryptionPage.qml"))
        self.assertEqual([use.strip() for use in uses], [
            "confirmEnabled: partitionName.text === page.status.partition",
            "onAboutToShow: partitionName.clear()",
            "onConfirmed: Encryption.requestEncrypt(partitionName.text)"])

    def test_the_bridge_asks_for_three_things(self):
        source = (ROOT / "galaxy_companion_kde/encryption_bridge.py").read_text()
        verbs = [node.args[0].value for node in ast.walk(ast.parse(source))
                 if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "_request"]
        self.assertEqual(sorted(verbs), ["cancel", "request-encrypt", "request-pin"])


if __name__ == "__main__":
    unittest.main()
