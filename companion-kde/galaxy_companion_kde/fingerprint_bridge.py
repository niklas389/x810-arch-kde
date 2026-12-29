# SPDX-License-Identifier: MIT
"""Fingerprint: the fingers fprintd has for this user, and adding, testing
and deleting them (upstream's fingerprint_page.py).

All of it goes through upstream's FingerprintManager, which runs upstream's
fprintd client (net.reactivated.Fprint on the system bus) in a process of its
own and reports each step.  Nothing here reads a template or talks to the
reader itself.

fprintd keeps a print under the name of a finger ("right-index-finger").
The page does not ask which finger it is: a new print takes the first of
fprintd's ten names that is free and is shown as "Fingerprint N", N being
that name's place in the list, so the lowest free number, as on Android.
The owner may give a print a name of their own; those are kept in
~/.config/galaxy-companion-kde/fingerprint-names.json and nowhere else.
"""
import json
import os
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from galaxy_companion import device
from galaxy_companion.fingerprint import FingerprintManager
from galaxy_companion.fingerprint_state import FINGERS, MAX_PRINTS

from .i18n import _

# fprintd's and the bus's own error names, as upstream's client shortens them.
NO_READER = ("NoSuchDevice",)
NO_SERVICE = ("ServiceUnknown", "NameHasNoOwner", "ServiceNotFound", "ChildExited", "NoSuchUnit")
DONE_ICON = "emblem-ok-symbolic"
PROBLEM_ICON = "dialog-warning"
READER_ICON = "fingerprint-symbolic"
# Upstream's estimate of the readings one finger takes.
READINGS_PER_FINGER = 17


NAME_LENGTH = 40


def names_file():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return Path(base) / "galaxy-companion-kde" / "fingerprint-names.json"


def read_names(path):
    """{fprintd's finger name: the owner's name for it}; {} for no file or a
    file that is not that."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {finger: name[:NAME_LENGTH] for finger, name in data.items()
            if finger in FINGERS and isinstance(name, str) and name.strip()}


def write_names(path, names):
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".new")
        temporary.write_text(json.dumps(names, indent=1, sort_keys=True) + "\n")
        temporary.replace(path)
    except OSError:
        pass    # the names are a convenience; the prints themselves are fprintd's


def default_label(finger):
    """"Fingerprint 3" for the third of fprintd's names."""
    if finger in FINGERS:
        return f"{_('Fingerprint')} {FINGERS.index(finger) + 1}"
    return _("Fingerprint")


def finger_label(finger, names=None):
    return (names or {}).get(finger) or default_label(finger)


def error_text(error):
    if error in NO_READER:
        return "fprintd found no fingerprint reader on this device."
    if error in NO_SERVICE:
        return "The fingerprint service (fprintd) is not installed or could not be started."
    if error in ("AlreadyInUse", "ClaimDevice"):
        return _("The reader is in use. Close the fingerprint dialog in Settings and try again.")
    if error in ("PermissionDenied", "NotAuthorized"):
        return _("Authorization was denied. Unlock your session and try again.")
    if error == "NoEnrolledPrints":
        return _("No saved fingerprints were found. Add one first.")
    if error == "AlreadyEnrolled":
        return _("That finger is already registered, or all ten spaces are occupied.")
    return _("The reader could not complete the request. Try again; details are saved in "
             "Diagnostics.")


# The Reader group before anything was asked of it.
IDLE = {
    "busy": False, "enrolling": False, "title": _("Ready"), "tone": "",
    "feedback": _("Add a fingerprint or start a test."), "feedbackTone": "",
    "icon": READER_ICON, "fraction": 0.0, "progressText": "", "samples": "",
    "cancelEnabled": False,
}


def progress(state):
    """(fraction, its text, the line under it) while a finger is enrolled."""
    status = state["status"]
    if state["aggregates"] or not state["contact_seen"] or status == "completed":
        coverage, accepted = state["coverage"], state["accepted"]
        remaining = max(0, READINGS_PER_FINGER - accepted) if status != "completed" else 0
        return coverage / 100, f"{coverage}%", _(
            "{accepted} valid readings · approximately {remaining} more · {retries} retries"
        ).format(accepted=accepted, remaining=remaining, retries=state["retries"])
    # fprintd's stages measure the algorithm's progress, not finger placements.
    fraction = min(0.99, state["stages"] / max(1, state["total_stages"]))
    return fraction, f"{round(fraction * 100)}%", _(
        "{stages} of {total} processing stages · {retries} retries"
    ).format(stages=state["stages"], total=state["total_stages"], retries=state["retries"])


def operation(state, busy, names=None):
    """The Reader group for one state of an enrolment, a test or a deletion."""
    status = state["status"]
    enrolling = state["mode"] == "enroll"
    title = {
        "starting": _("Preparing reader…"),
        "running": (_("Registering {finger}").format(
                        finger=finger_label(state.get("finger"), names))
                    if enrolling else _("Reading fingerprint…")),
        "stopping": _("Stopping safely…"),
        "completed": _("Fingerprint registered"),
        "matched": _("Fingerprint recognized"),
        "not-matched": _("Fingerprint not recognized"),
        "deleted": _("Fingerprint deleted"),
        "cancelled": _("Cancelled"),
        "timeout": _("Cancelled"),
        "failed": _("Could not complete the operation"),
    }.get(status, _("Ready"))
    feedback = {
        "place": (_("Place your finger on the fingerprint icon, hold briefly, then lift it "
                    "completely.") if enrolling
                  else _("Place your finger on the reader and hold until the result.")),
        "hold": _("Keep your finger still while the reader lights up."),
        "accepted": _("Good reading. Lift your finger and touch again at a slightly different "
                      "angle."),
        "retry": _("The reading was not clear. Lift your finger, cover the reader fully and "
                   "try again."),
    }.get(state.get("feedback"), "")
    feedback = {
        "completed": _("Ready to use at login and on the lock screen. The reader has been "
                       "released."),
        "matched": "",
        "not-matched": _("None of your saved fingerprints matched. You can scan again."),
        "deleted": _("Your other fingerprints and password are unchanged."),
        "cancelled": _("The reader is available again. You can start another operation."),
        "timeout": _("The reader is available again. You can start another operation."),
        "failed": error_text(state.get("error")),
        "starting": _("The system may ask for authorization. Do not touch the reader until "
                      "the icon appears."),
    }.get(status, feedback)
    feedback_tone = ""
    if status == "running" and state.get("feedback") in ("retry", "accepted"):
        feedback_tone = "error" if state["feedback"] == "retry" else "success"
    if status in ("completed", "matched", "deleted"):
        icon = DONE_ICON
    else:
        icon = PROBLEM_ICON if status in ("failed", "not-matched") else READER_ICON
    tone = ""
    if status in ("completed", "matched"):
        tone = "success"
    elif status in ("failed", "not-matched"):
        tone = "error"
    fraction, progress_text, samples = progress(state) if enrolling else (0.0, "", "")
    return {
        "busy": busy, "enrolling": enrolling, "title": title, "tone": tone,
        "feedback": feedback, "feedbackTone": feedback_tone, "icon": icon,
        "fraction": fraction, "progressText": progress_text, "samples": samples,
        "cancelEnabled": busy and status != "stopping",
    }


class FingerprintBridge(QObject):
    changed = Signal()
    logChanged = Signal()

    def __init__(self, parent=None, manager=FingerprintManager, names_path=None):
        super().__init__(parent)
        self._manager = manager(self._updated, self._finished)
        self._names_path = names_path or names_file()
        self._names = read_names(self._names_path)
        self._prints = []
        self._loaded = False
        self._list_error = ""
        self._matched = None
        self._operation = IDLE
        self._log = []
        self._last_line = None
        self._features = {
            # The generic overlay that shows where the reader is under the
            # screen, for a desktop without an integration of its own.
            "targetFallback": bool(device.current().fingerprint.get("sensor_rect")),
        }

    @Property("QVariantMap", constant=True)
    def features(self):
        return self._features

    @Property(bool, notify=changed)
    def running(self):
        """The reader is claimed or being asked: adding, testing, deleting."""
        return self._operation["busy"]

    @Property("QVariantMap", notify=changed)
    def saved(self):
        idle = self._loaded and not self._manager.running
        return {
            "loaded": self._loaded,
            "error": self._list_error,
            "description": _("{count} of {maximum} fingerprints registered").format(
                count=len(self._prints), maximum=MAX_PRINTS) if self._loaded else "",
            "prints": [{"finger": finger, "label": finger_label(finger, self._names),
                        "name": self._names.get(finger, ""),
                        "defaultLabel": default_label(finger),
                        "matched": finger == self._matched} for finger in self._prints],
            "canAdd": idle and self._next_free() is not None,
            "canTest": idle and bool(self._prints),
            "canDelete": idle,
        }

    @Property("QVariantMap", notify=changed)
    def operation(self):
        return self._operation

    @Property(str, notify=logChanged)
    def log(self):
        return "\n".join(self._log)

    @Slot()
    def refresh(self):
        if not self._manager.running:
            self._manager.start("list")
            self.changed.emit()

    def _begin(self, mode, finger=None):
        if self._manager.running:
            return
        self._log = []
        self._last_line = None
        self._matched = None
        self.logChanged.emit()
        self._manager.start(mode, finger)
        self.changed.emit()

    def _next_free(self):
        """The first of fprintd's names without a print, in a list that was
        read; None before that or with all ten taken."""
        if not self._loaded or len(self._prints) >= MAX_PRINTS:
            return None
        return next((finger for finger in FINGERS if finger not in self._prints), None)

    @Slot()
    def add(self):
        """Enrol a new print; which of fprintd's names it gets is not asked."""
        finger = self._next_free()
        if finger is not None and not self._manager.running:
            # A name left over for this place belongs to a print that is gone.
            self._set_name(finger, "")
            self._begin("enroll", finger)

    @Slot(str, str)
    def rename(self, finger, name):
        """The owner's name for a saved print; an empty one brings back
        "Fingerprint N"."""
        if finger in self._prints:
            self._set_name(finger, name)
            self.changed.emit()

    def _set_name(self, finger, name):
        name = " ".join(name.split())[:NAME_LENGTH]
        if name == self._names.get(finger, ""):
            return
        if name:
            self._names[finger] = name
        else:
            del self._names[finger]
        write_names(self._names_path, self._names)

    @Slot()
    def test(self):
        self._begin("scan")

    @Slot(str)
    def remove(self, finger):
        """Only after the page's question was answered with "Delete"."""
        self._begin("delete", finger)

    @Slot()
    def cancel(self):
        self._manager.stop()

    def _updated(self, state):
        if state["mode"] != "list":
            self._operation = operation(state, self._manager.running, self._names)
            if state["status"] == "matched":
                self._matched = state.get("matched_finger")
            line = (f"{state['status']} · {state.get('last_result', '')} · {state['coverage']}% · "
                    f"{state['accepted']} · {state['retries']}")
            if line != self._last_line:
                self._last_line = line
                self._log.append(line)
                self.logChanged.emit()
        self.changed.emit()

    def _finished(self, state):
        if state["mode"] == "list":
            self._loaded = state["status"] == "listed"
            if self._loaded:
                self._prints = state["prints"]
                self._list_error = ""
                # A print deleted here or anywhere else takes its name along.
                for finger in [f for f in self._names if f not in self._prints]:
                    self._set_name(finger, "")
            else:
                # What was listed before says nothing about now.
                self._prints = []
                self._list_error = error_text(state.get("error"))
            self.changed.emit()
            return
        if self._manager.log_path:
            self._log.append(self._manager.log_path)
            self.logChanged.emit()
        self.changed.emit()
        self.refresh()
