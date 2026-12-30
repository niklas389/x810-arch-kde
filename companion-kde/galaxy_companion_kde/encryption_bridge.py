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

OPENED = {"engine": "The storage controller's engine",
          "dm-crypt": "The processors (dm-crypt)"}
RECOVERY_KEY = {"yes": "There is one", "no": "MISSING",
                "broken": "MISSING (its entry is left, its key slot is not)"}
HEADER_COPY = {"current": "Made, of the header as it is now",
               "outdated": "Outdated: the header has changed since",
               "none": "None was made on this tablet"}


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
    return f"The PIN was {result.rstrip('.')}." if result not in ("", "set") else ""


def pin_note(values):
    """Why no PIN can be asked for; empty when one can."""
    if values["encrypted"] != "yes":
        return "The tablet is not encrypted: there is nothing for a PIN to open."
    if values["encrypting"] == "yes":
        return "The tablet is still being encrypted. That goes on at the next start."
    if values["recovery_key"] != "yes":
        return ("There is no recovery key. A PIN is set only when there is one: make it first, "
                "with the command below.")
    if values["request_pin"] == "yes":
        return "Asked for already. The next start asks for the new PIN."
    return ""


def state_rows(values):
    encrypted = values["encrypted"] == "yes"
    encryption = "Encrypted" if encrypted else "Not encrypted"
    if values["encrypting"] == "yes":
        encryption = "Begun, goes on at the next start"
    rows = [("Tablet", encryption)]
    if encrypted:
        rows += [("Encrypted and decrypted by", OPENED.get(values["opened"], "Not known")),
                 ("Boot PIN", "Set" if values["boot_pin"] == "yes" else "None"),
                 ("Recovery key", RECOVERY_KEY.get(values["recovery_key"], "Not known")),
                 ("Copy of the header", HEADER_COPY.get(values["header_copy"], "Not known"))]
    asked = [text for key, text in (("request_encrypt", "Encrypt the tablet"),
                                    ("request_pin", "Ask for a new boot PIN"))
             if values[key] == "yes"]
    rows.append(("At the next start", ", ".join(asked) or "Nothing asked for"))
    if values["pin_result"]:
        # Why not is said beside the button, where a sentence has the room.
        rows.append(("Last request for a PIN",
                     "The PIN was set" if values["pin_result"] == "set" else "The PIN was not set"))
    return [{"title": title, "value": value} for title, value in rows]


def terminal_rows(values):
    """What needs a key typed, or writes one down: no buttons, only the
    commands, each with what it does."""
    if values["encrypted"] != "yes":
        return [{"title": "Encrypt from a terminal",
                 "text": "Leaves the same request for the next start. It asks for the partition's name "
                         "too.",
                 "command": "sudo gts9p-encryption encrypt"}]
    recovery = values["recovery_key"] == "yes"
    rows = [{
        "title": "Make another recovery key" if recovery else "Make a recovery key",
        "text": ("Asks for a key that opens the tablet now, then shows the new recovery key once. "
                 "Write it down and keep it away from the tablet."
                 + (" The one that is there stays valid." if recovery else "")),
        "command": f"sudo systemd-cryptenroll --recovery-key {shlex.quote(values['device'])}"}]
    if values["boot_pin"] == "yes":
        rows.append({
            "title": "Take the boot PIN off",
            "text": "Asks for the recovery key or a passphrase. After that only those open the "
                    "tablet.",
            "command": "sudo gts9p-encryption pin-off"})
    if values["sector_size"] != ENGINE_SECTOR_SIZE:
        rows.append({
            "title": "Rewrite for the storage controller's engine",
            "text": ("Then the storage controller encrypts in place of the processors, which is "
                     "faster. Takes about half an hour and asks for every key."
                     + (" The boot PIN has to be taken off first and set again after."
                        if values["boot_pin"] == "yes" else "")),
            "command": "sudo gts9p-encryption engine"})
    rows.append({
        "title": "Copy the header",
        "text": "The header holds the key slots; without it nothing opens the tablet. In place of "
                "FILE name a new file on removable storage, or move the copy off the tablet "
                "straight away. It is as good as a key: it opens the tablet with every PIN, "
                "passphrase and recovery key that was valid when it was made. Make a new one "
                "after every change and destroy the older ones.",
        "command": "sudo gts9p-encryption header-backup FILE"})
    return rows


# Shown until the first reading arrives.
UNREAD = {
    "loaded": False, "error": "", "partition": "", "encrypted": False, "recoveryMissing": False,
    "pinSet": False, "canAskPin": False, "pinNote": "", "pinProblem": "", "canAskEncrypt": False,
    "encryptAsked": False, "pinAsked": False, "encryptProblem": "", "rows": [], "commands": [],
}


def view(values):
    """What the page shows for one reading."""
    if values.get("error"):
        return {**UNREAD, "error": values["error"]}
    encrypted = values["encrypted"] == "yes"
    note = pin_note(values)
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
    }


class EncryptionBridge(PolledBridge):
    stateChanged = Signal()
    busyChanged = Signal()
    # A request was left: the time to offer the restart.
    asked = Signal()
    changeFailed = Signal(str)

    def __init__(self, parent=None, privileged=run_privileged, read=read_state,
                 restart=show_restart_screen):
        super().__init__(REFRESH_MS, parent)
        self._privileged = privileged
        self._read = read
        self._restart = restart
        self._state = UNREAD
        self._busy = False
        # Something changed that a reading already under way may have missed.
        self._outdated = False
        self._reader = BackgroundRead(self._read_now, self)
        self._reader.finished.connect(self._show)
        self._reader.failed.connect(lambda reason: self._show({"error": reason}))

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        return self._state

    @Property(bool, notify=busyChanged)
    def busy(self):
        """A request is on its way, or polkit is asking."""
        return self._busy

    @Slot()
    def refresh(self):
        self._reader.start()

    def _read_now(self):
        self._outdated = False
        return self._read()

    def _show(self, values):
        state = view(values)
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
            if reason is None:
                if verb != "cancel":
                    self.asked.emit()
            elif isinstance(reason, Refused):
                self.changeFailed.emit(f"{failed_message}: not authorized")
            else:
                self.changeFailed.emit(f"{failed_message}: "
                                       + reason.removeprefix("gts9p-encryption: "))

        self._privileged(self, [REQUEST_HELPER, verb], done, typed)

    @Slot()
    def requestPin(self):
        self._request("request-pin", "No PIN was asked for")

    @Slot(str)
    def requestEncrypt(self, typed):
        """`typed` is the partition's name as the person wrote it: the yes
        that gts9p-encryption wants, which it checks itself."""
        self._request("request-encrypt", "Encrypting was not asked for", typed + "\n")

    @Slot()
    def cancelRequests(self):
        self._request("cancel", "Nothing was taken back")

    @Slot()
    def restart(self):
        def done(reason):
            if reason is not None:
                self.changeFailed.emit(f"Plasma did not show its restart screen: {reason}")

        self._restart(done)
