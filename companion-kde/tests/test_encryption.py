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

from galaxy_companion_kde import boot_check, encryption_bridge, restart
from galaxy_companion_kde.encryption_bridge import EncryptionBridge
from galaxy_companion_kde.helper import Refused

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT.parent / "packages/linux-gts9p/gts9p-encryption"
CHECK = TOOL.with_name("gts9p-boot-check")
NOTICE = TOOL.with_name("gts9p-security-notice")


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
        self.assertEqual(rows(view), {"Device encryption": "Off",
                                      "Scheduled for next restart": "Nothing"})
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
        self.assertEqual(rows(view)["Scheduled for next restart"], "Encrypt the tablet")

    def test_everything_in_place(self):
        view = shown()
        self.assertEqual(rows(view), {
            "Device encryption": "On", "Encryption engine": "Hardware (storage controller)",
            "Boot PIN": "Set", "Recovery key": "Set up",
            "Header backup": "Up to date",
            "Scheduled for next restart": "Nothing"})
        self.assertTrue(view["pinSet"] and view["canAskPin"])
        self.assertFalse(view["canAskEncrypt"] or view["recoveryMissing"])
        self.assertEqual(commands(view), [
            "sudo systemd-cryptenroll --recovery-key /dev/disk/by-partlabel/linuxroot",
            "sudo gts9p-encryption pin-off", "sudo gts9p-encryption header-backup FILE"])

    def test_without_a_pin(self):
        view = shown(boot_pin="no")
        self.assertEqual(rows(view)["Boot PIN"], "Not set")
        self.assertTrue(view["canAskPin"])
        self.assertFalse(view["pinSet"])
        self.assertNotIn("sudo gts9p-encryption pin-off", commands(view))

    def test_no_pin_without_a_recovery_key_that_opens(self):
        for recovery in ("no", "broken"):
            view = shown(recovery_key=recovery, boot_pin="no")
            self.assertTrue(view["recoveryMissing"])
            self.assertFalse(view["canAskPin"])
            self.assertIn("Create a recovery key first", view["pinNote"])
            self.assertTrue(rows(view)["Recovery key"].startswith("Not "))

    def test_the_layout_that_the_engine_does_not_serve(self):
        view = shown(opened="dm-crypt", sector_size="4096")
        self.assertEqual(rows(view)["Encryption engine"], "Software (processor)")
        engine = next(row for row in view["commands"] if row["command"].endswith(" engine"))
        self.assertIn("Remove the boot PIN first", engine["text"])
        self.assertNotIn("sudo gts9p-encryption engine", commands(shown(opened="dm-crypt")))

    def test_header_copies(self):
        self.assertEqual(rows(shown(header_copy="outdated"))["Header backup"],
                         "Out of date: keys have changed since")
        self.assertEqual(rows(shown(header_copy="none"))["Header backup"],
                         "Not created")

    def test_a_pin_asked_for(self):
        view = shown(request_pin="yes")
        self.assertTrue(view["pinAsked"])
        self.assertFalse(view["canAskPin"])
        self.assertEqual(rows(view)["Scheduled for next restart"], "Set a new boot PIN")

    def test_what_came_of_the_last_request(self):
        view = shown(pin_result="set")
        self.assertEqual(rows(view)["Last PIN change"], "Completed")
        self.assertEqual(view["pinProblem"], "")
        view = shown(pin_result="not set: no PIN was given")
        self.assertEqual(rows(view)["Last PIN change"], "Not completed")
        self.assertEqual(view["pinProblem"], "The boot PIN wasn't changed: no PIN was given.")

    def test_still_being_encrypted(self):
        view = shown(encrypting="yes", boot_pin="no")
        self.assertEqual(rows(view)["Device encryption"], "In progress: continues at the next restart")
        self.assertFalse(view["canAskPin"])

    def test_a_storage_without_encryption(self):
        self.assertTrue(shown(**FakeEncryption.PLAIN)["unprotected"])
        self.assertFalse(shown(**{**FakeEncryption.PLAIN, "request_encrypt": "yes"})["unprotected"])
        self.assertFalse(shown()["unprotected"] or shown(encrypting="yes")["unprotected"])
        self.assertFalse(encryption_bridge.view({"error": "x"})["unprotected"])

    def test_switching_off(self):
        for index, choice in enumerate(("never", "4", "8", "12", "24", "48")):
            view = shown(switch_off=choice)
            self.assertEqual((view["canSwitchOff"], view["switchOffIndex"], view["switchOffDamaged"]),
                             (True, index, False))
        view = shown(switch_off="damaged")
        self.assertEqual((view["switchOffIndex"], view["switchOffDamaged"]), (-1, True))
        self.assertFalse(shown(**FakeEncryption.PLAIN)["canSwitchOff"])
        # A linux-gts9p from before the setting.
        values = FakeEncryption().values
        del values["switch_off"]
        self.assertFalse(encryption_bridge.view(encryption_bridge.parse(
            "".join(f"{key}={value}\n" for key, value in values.items())))["canSwitchOff"])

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
                                  restart=self.side.restart, read_check=self.side.read_check)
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
        bridge = EncryptionBridge(privileged=side.privileged, read=side.read, restart=side.restart,
                                  read_check=side.read_check)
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
        self.assertEqual(self.failures, ["Couldn't schedule encryption: not asked for"])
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
        self.assertEqual(self.failures, ["Couldn't schedule the PIN change: not authorized"])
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

    def test_choosing_when_it_switches_off(self):
        bridge = self.bridge()
        self.assertEqual(len(bridge.switchOffChoices), len(encryption_bridge.SWITCH_OFF))
        for index in (3, 0):
            bridge.setSwitchOff(index)
            self.assertTrue(wait_until(lambda: bridge.state["switchOffIndex"] == index))
        self.assertEqual(self.requests(), [("switch-off-12", None), ("switch-off-never", None)])
        self.side.refusal = Refused("no")
        bridge.setSwitchOff(1)
        self.assertTrue(wait_until(lambda: self.failures))
        self.assertEqual(self.failures, ["Couldn't change when the tablet switches off: not authorized"])
        self.assertEqual((bridge.state["switchOffIndex"], self.asked), (0, []))

    def test_confirming_changes(self):
        bridge = self.bridge()
        self.assertFalse(bridge.bootCheck["shown"])
        self.side.found(result="changed", recovery="changed")
        bridge.refresh()
        self.assertTrue(wait_until(lambda: bridge.bootCheck["canConfirm"]))
        self.side.refusal = "gts9p-boot-check: there is nothing to accept"
        bridge.confirmChanges()
        self.assertTrue(wait_until(lambda: self.failures))
        self.assertEqual(self.failures, ["Couldn't confirm the changes: there is nothing to accept"])
        self.side.refusal = None
        bridge.confirmChanges()
        self.assertTrue(wait_until(lambda: not bridge.bootCheck["canConfirm"]))
        self.assertEqual(self.requests(), [("accept-changes", None)] * 2)
        self.assertEqual(self.asked, [])

    def test_the_check_is_shown_when_the_state_cannot_be_read(self):
        bridge = self.bridge()
        self.side.unreadable = "not authorized"
        self.side.found(result="changed", boot="changed")
        bridge.refresh()
        self.assertTrue(wait_until(lambda: bridge.bootCheck["softwareChanged"]))
        self.assertEqual(bridge.state["error"], "not authorized")

    def test_the_reminder(self):
        bridge = self.bridge(**FakeEncryption.PLAIN)
        self.assertTrue(bridge.reminder)
        bridge.setReminder(False)
        self.assertFalse(bridge.reminder)
        off = self.tablet.root / "config/gts9p-security/no-encryption-reminder"
        self.assertTrue(off.is_file())
        bridge.setReminder(False)
        bridge.setReminder(True)
        self.assertTrue(bridge.reminder)
        off.parent.rmdir()
        off.parent.touch()  # no directory can be made there
        bridge.setReminder(False)
        self.assertEqual(len(self.failures), 1)

    def test_the_restart_is_plasma_s(self):
        bridge = self.bridge()
        bridge.restart()
        self.assertEqual((self.side.restarts, self.failures), (1, []))
        self.side.restart_failure = "no such name"
        bridge.restart()
        self.assertEqual(self.failures, ["Couldn't open the restart dialog: no such name"])
        self.assertEqual(self.side.requests, [])  # nothing privileged


class BootCheck(unittest.TestCase):
    """The results of gts9p-boot-check, from a file."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.result = Path(directory.name) / "result"
        self.boot_id = Path(directory.name) / "boot_id"
        self.boot_id.write_text("this-start\n")

    def view(self, **results):
        side = FakeEncryption()
        side.found(start="this-start", **results)
        self.result.write_text("format=1\n" + "".join(
            f"{key}={value}\n" for key, value in side.check.items()))
        return boot_check.view(boot_check.read(self.result, self.boot_id))

    def test_nothing_changed(self):
        view = self.view()
        self.assertEqual(view["summary"], "No changes found")
        self.assertEqual({row["value"] for row in view["rows"]}, {"Unchanged"})
        self.assertFalse(view["changed"] or view["canConfirm"] or view["problem"])
        view = self.view(vbmeta="recorded", recovery="recorded", header="recorded")
        self.assertEqual(view["rows"][3]["value"], "Saved for comparison")
        self.assertFalse(view["changed"] or view["canConfirm"])

    def test_changes(self):
        view = self.view(result="changed", recovery="changed", header="changed")
        self.assertEqual(view["changed"], "recovery system, encryption keys")
        self.assertTrue(view["canConfirm"] and view["ownChange"])
        self.assertFalse(view["softwareChanged"])
        for name in ("boot", "init_boot", "vendor_boot", "dtbo"):
            view = self.view(result="changed", **{name: "changed"})
            self.assertEqual(view["changed"], "startup software")
            self.assertTrue(view["softwareChanged"])
            self.assertFalse(view["canConfirm"])

    def test_what_could_not_be_compared(self):
        view = self.view(result="incomplete", boot="unreadable")
        self.assertEqual(view["summary"], "Not everything could be checked")
        self.assertFalse(view["changed"] or view["canConfirm"])
        view = self.view(result="incomplete", recovery="unknown")
        self.assertTrue(view["canConfirm"])
        self.assertFalse(view["ownChange"] or view["changed"])

    def test_no_keys_without_encryption(self):
        titles = [row["title"] for row in self.view(encrypted="no")["rows"]]
        self.assertNotIn("Encryption keys", titles)
        view = self.view(encrypted="no", result="changed", header="changed")
        self.assertEqual(view["changed"], "encryption keys")

    def test_an_earlier_start_s_results_are_not_shown(self):
        self.view(result="changed", boot="changed")
        self.boot_id.write_text("next-start\n")
        view = boot_check.view(boot_check.read(self.result, self.boot_id))
        self.assertEqual((view["summary"], view["changed"], view["rows"]),
                         ("Runs shortly after startup", "", []))

    def test_no_results(self):
        self.assertFalse(boot_check.view(boot_check.read(self.result, self.boot_id))["shown"])

    def test_damaged_results(self):
        self.view()
        good = self.result.read_bytes()
        for text in (b"", b"\xff\xfe\x00", good[:60], good.replace(b"format=1", b"format=2"),
                     good.replace(b"boot=ok", b"boot=fine"), good.replace(b"recovery=ok", b"")):
            self.result.write_bytes(text)
            view = boot_check.view(boot_check.read(self.result, self.boot_id))
            self.assertIn("damaged", view["problem"], text)
            self.assertFalse(view["canConfirm"] or view["changed"])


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


@unittest.skipUnless(CHECK.is_file(), "no checkout")
class Check(unittest.TestCase):
    """The same for the check at each start and the notification at login
    (their own cases are in packages/linux-gts9p/test-boot-check)."""

    def test_the_format(self):
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run([str(CHECK), "run"], capture_output=True, check=True, env={
                "PATH": "/usr/bin", "GTS9P_STATE": directory, "GTS9P_ROOT_PART": f"{directory}/none",
                "GTS9P_PARTITIONS": directory, "GTS9P_MODULES": directory,
                "GTS9P_PACMAN_LOCK": f"{directory}/none"})
            values = boot_check.read(f"{directory}/boot-check.result")
        self.assertEqual(set(values), {"format", *boot_check.KEYS})
        view = boot_check.view(values)
        self.assertEqual(view["summary"], "Not everything could be checked")

    def test_the_reminder_s_file(self):
        with mock.patch.dict("os.environ", {"XDG_CONFIG_HOME": "/config"}):
            path = str(boot_check._reminder_off())
        self.assertIn(path.replace("/config", "${XDG_CONFIG_HOME:-$HOME/.config}", 1) + "\n",
                      NOTICE.read_text())

    def test_the_helper_s_words(self):
        helper = TOOL.with_name("gts9p-encryption-companion").read_text()
        words = set(re.findall(r"^\t([a-z0-9-]+)\) verb=", helper, re.M))
        self.assertEqual(words, {"state", "cancel", "request-pin", "request-encrypt", "accept-changes",
                                 *(verb for _choice, _text, verb in encryption_bridge.SWITCH_OFF)})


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

    def test_what_the_bridge_asks_for(self):
        source = (ROOT / "galaxy_companion_kde/encryption_bridge.py").read_text()
        verbs = [ast.unparse(node.args[0]) for node in ast.walk(ast.parse(source))
                 if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "_request"]
        self.assertEqual(sorted(verbs), ["'accept-changes'", "'cancel'", "'request-encrypt'",
                                         "'request-pin'", "SWITCH_OFF[index][2]"])


if __name__ == "__main__":
    unittest.main()
