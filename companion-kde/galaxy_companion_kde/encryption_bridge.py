# SPDX-License-Identifier: MIT
"""Encryption: how the encrypted root of the tablet stands, and the requests
that the next start acts on (a page of our own; the work is done by
gts9p-encryption of linux-gts9p and by the early boot).

No PIN, passphrase or recovery key passes through this application: there is
no field for one, and the helper reads none.  Adding a key to the volume
needs a key that is on it already, and a desktop session is the wrong place
to type one, because other programs of the session may read along.  So the
page only leaves a request; the tablet asks for a new PIN itself, on the
keyboard of its early boot, after it was opened at that start as always.
What cannot be done that way is named as a command for a terminal.
"""
import os
import shlex
import subprocess

from PySide6.QtCore import Property, Signal, Slot

from . import boot_check
from .background import BackgroundRead
from .helper import Refused, failure, run_privileged
from .polling import PolledBridge
from .restart import show_restart_screen

COMMAND = "/usr/bin/gts9p-encryption"
# Two programs, because pkexec picks the polkit action by the program: the
# first only reads and runs without a question, the second asks every time.
STATE_HELPER = "/usr/libexec/gts9p-encryption-companion-state"
REQUEST_HELPER = "/usr/libexec/gts9p-encryption-companion"
# Little changes while the page is on screen, and every reading is a pkexec
# run that the journal notes: once a minute (it is read at once when the page
# comes up and after each request).
REFRESH_MS = 60000
READ_TIMEOUT_SECONDS = 30
# What "gts9p-encryption state" prints; the format's number is its own.
FORMAT = "1"
KEYS = ("partition", "device", "encrypted", "encrypting", "opened", "sector_size",
        "recovery_key", "boot_pin", "header_copy", "request_encrypt", "request_pin",
        "encrypt_failed", "pin_result")
# The sector size that the storage controller's engine serves.
ENGINE_SECTOR_SIZE = "512"

OPENED = {"engine": "Hardware (storage controller)",
          "dm-crypt": "Software (processor)"}
RECOVERY_KEY = {"yes": "Set up", "no": "Not set up",
                "broken": "Not usable: create a new one"}
# When a locked tablet switches off: the helper's request for each choice.
SWITCH_OFF = (("never", "Never", "switch-off-never"), ("4", "After 4 hours", "switch-off-4"),
              ("8", "After 8 hours", "switch-off-8"), ("12", "After 12 hours", "switch-off-12"),
              ("24", "After 24 hours", "switch-off-24"), ("48", "After 48 hours", "switch-off-48"))
HEADER_COPY = {"current": "Up to date",
               "outdated": "Out of date: keys have changed since",
               "none": "Not created"}


def available():
    """linux-gts9p, the tablet's kernel package, brings the command."""
    return os.path.exists(COMMAND)


def parse(text):
    """The key=value lines of "gts9p-encryption state"; ValueError when they
    are not what this page knows."""
    values = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    if values.get("format") != FORMAT:
        raise ValueError("the state is in a format that this version does not know")
    missing = [key for key in KEYS if key not in values]
    if missing:
        raise ValueError(f"the state does not say: {', '.join(missing)}")
    return values


def read_state():
    """One reading through the helper: its values, or {"error": why not}."""
    if not os.path.exists(STATE_HELPER):
        return {"error": f"the helper {STATE_HELPER} is not installed"}
    try:
        run = subprocess.run(["pkexec", STATE_HELPER], stdin=subprocess.DEVNULL,
                             capture_output=True, timeout=READ_TIMEOUT_SECONDS, check=False)
        reason = failure(run.returncode, run.returncode < 0,
                         run.stderr.decode(errors="replace").strip())
        return {"error": reason} if reason else parse(run.stdout.decode(errors="replace"))
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        return {"error": str(error)}


def pin_problem(result):
    """What the early boot wrote when it set no PIN ("not set: why"), as a
    sentence; empty for "set" and for no request at all."""
    if result in ("", "set"):
        return ""
    why = result.rstrip(".")
    why = why[len("not set: "):] if why.startswith("not set: ") else why
    return f"The boot PIN wasn't changed: {why}."


def pin_note(values):
    """Why no PIN can be asked for; empty when one can."""
    if values["encrypted"] != "yes":
        return "Turn on device encryption first."
    if values["encrypting"] == "yes":
        return "Encryption is still in progress. It continues at the next restart."
    if values["recovery_key"] != "yes":
        return "Create a recovery key first, using the command under Advanced."
    if values["request_pin"] == "yes":
        return "Scheduled. You'll be asked for the new PIN at the next restart."
    return ""


def state_rows(values):
    encrypted = values["encrypted"] == "yes"
    encryption = "On" if encrypted else "Off"
    if values["encrypting"] == "yes":
        encryption = "In progress: continues at the next restart"
    rows = [("Device encryption", encryption)]
    if encrypted:
        rows += [("Encryption engine", OPENED.get(values["opened"], "Unknown")),
                 ("Boot PIN", "Set" if values["boot_pin"] == "yes" else "Not set"),
                 ("Recovery key", RECOVERY_KEY.get(values["recovery_key"], "Unknown")),
                 ("Header backup", HEADER_COPY.get(values["header_copy"], "Unknown"))]
    asked = [text for key, text in (("request_encrypt", "Encrypt the tablet"),
                                    ("request_pin", "Set a new boot PIN"))
             if values[key] == "yes"]
    rows.append(("Scheduled for next restart", ", ".join(asked) or "Nothing"))
    if values["pin_result"]:
        # Why not is said beside the button, where a sentence has the room.
        rows.append(("Last PIN change",
                     "Completed" if values["pin_result"] == "set" else "Not completed"))
    return [{"title": title, "value": value} for title, value in rows]


def terminal_rows(values):
    """What needs a key typed, or writes one down: no buttons, only the
    commands, each with what it does."""
    if values["encrypted"] != "yes":
        return [{"title": "Turn on encryption from a terminal",
                 "text": "Schedules the same request for the next restart. You'll be asked to type "
                         "the partition name to confirm.",
                 "command": "sudo gts9p-encryption encrypt"}]
    recovery = values["recovery_key"] == "yes"
    rows = [{
        "title": "Create another recovery key" if recovery else "Create a recovery key",
        "text": ("You'll be asked for a current key, then shown the new recovery key once. "
                 "Write it down and store it somewhere other than this tablet. The next startup "
                 "check reports changed encryption keys; confirm the change then."
                 + (" Your existing recovery key stays valid." if recovery else "")),
        "command": f"sudo systemd-cryptenroll --recovery-key {shlex.quote(values['device'])}"}]
    if values["boot_pin"] == "yes":
        rows.append({
            "title": "Remove the boot PIN",
            "text": "You'll be asked for the recovery key or a passphrase. Afterwards, only those "
                    "unlock the tablet.",
            "command": "sudo gts9p-encryption pin-off"})
    if values["sector_size"] != ENGINE_SECTOR_SIZE:
        rows.append({
            "title": "Switch to hardware encryption",
            "text": ("Re-encrypts the storage so that the storage controller does the work "
                     "instead of the processor, which is faster. Takes about 30 minutes and asks "
                     "for every key."
                     + (" Remove the boot PIN first and set it again afterwards."
                        if values["boot_pin"] == "yes" else "")),
            "command": "sudo gts9p-encryption engine"})
    rows.append({
        "title": "Back up the encryption header",
        "text": "The header holds the keys that unlock your data; if it is damaged, nothing can "
                "unlock the tablet. Replace FILE with a new file on removable storage, or move "
                "the backup off the tablet right away. Treat it like a key: it unlocks the tablet "
                "with any PIN, passphrase or recovery key that was valid when it was made. Create "
                "a new backup after every change and destroy older ones.",
        "command": "sudo gts9p-encryption header-backup FILE"})
    return rows


# Shown until the first reading arrives.
UNREAD = {
    "loaded": False, "error": "", "partition": "", "encrypted": False, "recoveryMissing": False,
    "pinSet": False, "canAskPin": False, "pinNote": "", "pinProblem": "", "canAskEncrypt": False,
    "encryptAsked": False, "pinAsked": False, "encryptProblem": "", "rows": [], "commands": [],
    "unprotected": False, "canSwitchOff": False, "switchOffIndex": -1, "switchOffDamaged": False,
}


def view(values):
    """What the page shows for one reading."""
    if values.get("error"):
        return {**UNREAD, "error": values["error"]}
    encrypted = values["encrypted"] == "yes"
    note = pin_note(values)
    # Not said by a linux-gts9p from before the setting.
    switch_off = values.get("switch_off", "")
    choices = [choice for choice, _text, _verb in SWITCH_OFF]
    return {
        "loaded": True, "error": "",
        "partition": values["partition"],
        "encrypted": encrypted,
        "recoveryMissing": encrypted and values["recovery_key"] != "yes",
        "pinSet": values["boot_pin"] == "yes",
        "canAskPin": not note,
        "pinNote": note,
        "pinProblem": pin_problem(values["pin_result"]),
        "canAskEncrypt": not encrypted and values["request_encrypt"] != "yes",
        "encryptAsked": values["request_encrypt"] == "yes",
        "pinAsked": values["request_pin"] == "yes",
        "encryptProblem": values["encrypt_failed"],
        "rows": state_rows(values),
        "commands": terminal_rows(values),
        "unprotected": not encrypted and values["request_encrypt"] != "yes",
        "canSwitchOff": encrypted and switch_off != "",
        "switchOffIndex": choices.index(switch_off) if switch_off in choices else -1,
        "switchOffDamaged": switch_off == "damaged",
    }


class EncryptionBridge(PolledBridge):
    stateChanged = Signal()
    bootCheckChanged = Signal()
    reminderChanged = Signal()
    busyChanged = Signal()
    # A request was left: the time to offer the restart.
    asked = Signal()
    changeFailed = Signal(str)

    def __init__(self, parent=None, privileged=run_privileged, read=read_state,
                 restart=show_restart_screen, read_check=boot_check.read):
        super().__init__(REFRESH_MS, parent)
        self._privileged = privileged
        self._read = read
        self._read_check = read_check
        self._restart = restart
        self._state = UNREAD
        self._boot_check = boot_check.NONE
        self._busy = False
        # Something changed that a reading already under way may have missed.
        self._outdated = False
        self._reader = BackgroundRead(self._read_now, self)
        self._reader.finished.connect(self._show)
        self._reader.failed.connect(lambda reason: self._show(({"error": reason}, None)))

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        return self._state

    @Property(bool, notify=busyChanged)
    def busy(self):
        """A request is on its way, or polkit is asking."""
        return self._busy

    @Property("QVariantMap", notify=bootCheckChanged)
    def bootCheck(self):
        """What the check at this start found (boot_check.view)."""
        return self._boot_check

    @Property("QStringList", constant=True)
    def switchOffChoices(self):
        return [text for _choice, text, _verb in SWITCH_OFF]

    @Property(bool, notify=reminderChanged)
    def reminder(self):
        """Whether a login says that the storage is not encrypted."""
        return boot_check.reminder()

    @Slot(bool)
    def setReminder(self, enabled):
        try:
            boot_check.set_reminder(enabled)
        except OSError as error:
            self.changeFailed.emit(f"Couldn't change the reminder: {error.strerror}")
        self.reminderChanged.emit()

    @Slot()
    def refresh(self):
        self._reader.start()

    def _read_now(self):
        self._outdated = False
        return self._read(), self._read_check()

    def _show(self, reading):
        values, check = reading
        state, found = view(values), boot_check.view(check)
        if found != self._boot_check:
            self._boot_check = found
            self.bootCheckChanged.emit()
        # The same again would only build the page's rows anew.
        if state != self._state:
            self._state = state
            self.stateChanged.emit()
        if self._outdated:
            self._reader.start()

    def _set_busy(self, busy):
        self._busy = busy
        self.busyChanged.emit()

    def _request(self, verb, failed_message, typed=None):
        if self._busy:
            return
        self._set_busy(True)

        def done(reason):
            self._set_busy(False)
            # Whatever happened: show what is asked for now.
            self._outdated = True
            self._reader.start()
            if reason is not None:
                # A box that was changed shows the setting again.
                self.stateChanged.emit()
            if reason is None:
                if verb in ("request-pin", "request-encrypt"):
                    self.asked.emit()
            elif isinstance(reason, Refused):
                self.changeFailed.emit(f"{failed_message}: not authorized")
            else:
                self.changeFailed.emit(f"{failed_message}: "
                                       + reason.removeprefix("gts9p-encryption: ")
                                       .removeprefix("gts9p-boot-check: "))

        self._privileged(self, [REQUEST_HELPER, verb], done, typed)

    @Slot()
    def requestPin(self):
        self._request("request-pin", "Couldn't schedule the PIN change")

    @Slot(str)
    def requestEncrypt(self, typed):
        """`typed` is the partition's name as the person wrote it: the yes
        that gts9p-encryption wants, which it checks itself."""
        self._request("request-encrypt", "Couldn't schedule encryption", typed + "\n")

    @Slot()
    def cancelRequests(self):
        self._request("cancel", "Couldn't cancel the request")

    @Slot()
    def confirmChanges(self):
        """The changes that the check found are the owner's own."""
        self._request("accept-changes", "Couldn't confirm the changes")

    @Slot(int)
    def setSwitchOff(self, index):
        self._request(SWITCH_OFF[index][2], "Couldn't change when the tablet switches off")

    @Slot()
    def restart(self):
        def done(reason):
            if reason is not None:
                self.changeFailed.emit(f"Couldn't open the restart dialog: {reason}")

        self._restart(done)
