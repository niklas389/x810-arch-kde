# SPDX-License-Identifier: MIT
"""Dualboot: which system starts next, and the restarts into recovery and
Download mode (the Dualboot page of upstream's window.py).

Everything privileged happens in upstream's helpers behind polkit, started
by upstream's own boot_sets module exactly as its window starts them: this
bridge only asks and reports.  The factory reset is the one helper upstream's
window runs itself.
"""
import os

from PySide6.QtCore import Property, QObject, Signal, Slot

from galaxy_companion import boot_sets, device

from .helper import Refused, run_privileged
from .i18n import _

FACTORY_RESET_HELPER = "/usr/libexec/galaxy-companion-factory-reset"
# The helper erases and then hands over to GNOME's first-time setup; without
# it the helper refuses (its INITIAL_SETUP), so the row is not offered.
FACTORY_RESET_SETUP = "/usr/libexec/gnome-initial-setup"


def reboot_mode_rows(modes):
    known = {
        "recovery": (_("Recovery"), _("The recovery partition, such as TWRP."),
                     "system-reboot-symbolic"),
        "download": (_("Download mode"), _("For flashing with Odin or Heimdall over USB."),
                     "folder-download-symbolic"),
    }
    return [{"mode": mode, "title": known[mode][0], "subtitle": known[mode][1],
             "icon": known[mode][2]} for mode in modes]


def format_size(value):
    """Sizes people recognise: GB as the disk is sold, not GiB."""
    gb = value / 1_000_000_000
    return f"{gb:.0f} GB" if gb >= 100 else f"{gb:.1f} GB"


def icon_for(entry):
    # Older helpers report no kind; their Linux set was always "ubuntu".
    kind = entry.get("kind") or ("linux" if "ubuntu" in entry["id"].lower() else "android")
    return "computer-symbolic" if kind == "linux" else "phone-symbolic"


def switch_action(label, set_id, reboot, suggested=False):
    return {"label": label, "set": set_id, "reboot": reboot, "suggested": suggested}


def system_rows(status):
    """The Systems list for one reading of galaxy-companion-boot-status."""
    sets = status.get("sets", [])
    current = status.get("current")
    # Older helpers report no "running": then what the partitions hold is
    # taken to be what is running.
    running = status.get("running", current)
    labels = {entry["id"]: entry["label"] for entry in sets}
    rows = []
    if current is None:
        rows.append({
            "title": _("Unknown system"),
            "subtitle": _("The boot partitions hold images that are not saved, such as a new "
                          "kernel. Restart Linux once and it saves them by itself."),
            "icon": "dialog-warning", "running": False, "actions": []})
    # The running system first: it is the answer to "where am I".
    for entry in sorted(sets, key=lambda e: e["id"] != running):
        row = {"title": entry["label"], "icon": icon_for(entry), "running": False,
               "actions": []}
        if entry["id"] == running:
            row["running"] = True
            if current is not None and current != running:
                row["subtitle"] = _("In use now. {system} starts on the next restart.").format(
                    system=labels.get(current, current))
                row["actions"].append(switch_action(_("Keep this system"), entry["id"], False))
            else:
                row["subtitle"] = _("In use now")
        elif entry["complete"]:
            if entry["id"] == current:
                row["subtitle"] = _("Starts on the next restart.")
            else:
                row["subtitle"] = _("Ready to boot.")
                row["actions"].append(switch_action(_("On next restart"), entry["id"], False))
            row["actions"].append(switch_action(_("Restart now"), entry["id"], True, True))
        else:
            row["subtitle"] = _("Its images are missing or the wrong size.")
        rows.append(row)
    return rows


def storage(store):
    """The storage bar: one bar for the whole disk, split by system.  Linux
    shows what it uses; Android's share is plain, because its usage cannot be
    read from here."""
    linux, android = store.get("linux"), store.get("android")
    total = (linux["total"] if linux else 0) + (android["total"] if android else 0)
    if not total:
        return None
    segments, legend = [], []
    if linux:
        if linux["known"] and linux["used"]:
            segments.append({"kind": "used", "fraction": linux["used"] / total})
            segments.append({"kind": "free",
                             "fraction": (linux["total"] - linux["used"]) / total})
        else:
            segments.append({"kind": "free", "fraction": linux["total"] / total})
        legend.append({"kind": "used", "title": "Linux",
                       "detail": _("{used} of {total} used").format(
                           used=format_size(linux["used"]), total=format_size(linux["total"]))})
    if android:
        segments.append({"kind": "android", "fraction": android["total"] / total})
        legend.append({"kind": "android", "title": "Android",
                       "detail": format_size(android["total"])})
    return {"segments": segments, "legend": legend}


def view(status):
    """What the page shows for one reading: the explanation for a device with
    one system saved ("empty"), or the systems and their storage."""
    if status.get("error"):
        return {"face": "content", "storage": None, "rows": [{
            "title": _("Could not read the system"), "subtitle": status["error"],
            "icon": "dialog-error-symbolic", "running": False, "actions": []}]}
    if len(status.get("sets", [])) < 2:
        return {"face": "empty", "storage": None, "rows": []}
    return {"face": "content", "rows": system_rows(status),
            "storage": storage(status.get("storage", {}))}


class DualbootBridge(QObject):
    viewChanged = Signal()
    progressChanged = Signal()
    busyChanged = Signal()
    noaskChanged = Signal()
    failed = Signal(str)

    def __init__(self, parent=None, boot=boot_sets, privileged=run_privileged):
        super().__init__(parent)
        self._boot = boot
        self._privileged = privileged
        partitions = ", ".join(name for name, _size, _fallback
                               in device.current().boot_partitions)
        self._features = {
            "systemsDescription": _(
                "The systems take turns on the boot partitions ({partitions}). "
                "The device restarts into the one you choose; your files stay "
                "where they are.").format(partitions=partitions),
            "rebootModes": reboot_mode_rows(boot.reboot_modes()),
            "noask": boot.noask_available(),
            "factoryReset": (os.path.exists(FACTORY_RESET_HELPER)
                             and os.path.exists(FACTORY_RESET_SETUP)),
        }
        self._view = {"face": "content", "storage": None, "rows": [{
            "title": _("Reading…"), "subtitle": _("Checking the boot partitions."),
            "icon": "", "running": False, "actions": []}]}
        self._progress = ""
        self._busy = False
        self._reading = False
        # Unknown until a reading says it: the switch then stays as it is
        # and cannot be used, rather than claim a state nobody could read.
        self._noask = {"known": False, "enabled": False, "busy": False}

    @Property("QVariantMap", constant=True)
    def features(self):
        return self._features

    @Property("QVariantMap", notify=viewChanged)
    def view(self):
        return self._view

    @Property(str, notify=progressChanged)
    def progress(self):
        """What the last switch or restart reported."""
        return self._progress

    @Property(bool, notify=busyChanged)
    def busy(self):
        """A switch or a special restart is under way."""
        return self._busy

    @Property("QVariantMap", notify=noaskChanged)
    def noask(self):
        return self._noask

    def _set_progress(self, text):
        self._progress = text
        self.progressChanged.emit()

    def _set_busy(self, busy):
        self._busy = busy
        self.busyChanged.emit()

    @Slot()
    def refresh(self):
        if not self._reading:
            self._reading = True
            self._boot.read_status(self._status_ready)

    def _status_ready(self, status):
        self._reading = False
        if "noask" in status:
            self._noask_settled(bool(status["noask"]))
        self._view = view(status)
        self.viewChanged.emit()

    @Slot(str, bool)
    def switchTo(self, set_id, reboot):
        if self._busy:
            return
        self._set_busy(True)
        self._set_progress(_("Writing the boot partitions…"))

        def finished(ok):
            if ok and reboot:
                return  # the device is restarting
            if not ok:
                # Under the helper's own last message, which says why.
                self._set_progress("\n".join(filter(None, (self._progress, _(
                    "It did not finish. Nothing was restarted; check the message above.")))))
            self._set_busy(False)
            self.refresh()

        self._boot.switch(set_id, reboot,
                          lambda event: self._set_progress(self._boot.describe(event)), finished)

    @Slot(str)
    def rebootInto(self, mode):
        if self._busy:
            return
        self._set_busy(True)

        def done(ok, message):
            self._set_busy(False)
            if not ok and message:
                self._set_progress(message)

        self._boot.reboot_into(mode, done)

    def _noask_settled(self, enabled):
        self._noask = {"known": True, "enabled": enabled, "busy": False}
        self.noaskChanged.emit()

    @Slot(bool)
    def setNoask(self, enabled):
        if self._noask["busy"] or not self._noask["known"]:
            return
        # Shown as asked until the answer comes back: the state read back
        # from the system, so a dismissed password prompt reverts it.
        self._noask = {"known": True, "enabled": enabled, "busy": True}
        self.noaskChanged.emit()
        self._boot.set_noask(enabled, self._noask_settled)

    @Slot()
    def factoryReset(self):
        """Only after the page's question was answered with "Erase and
        restart"."""
        def done(reason):
            # Success restarts the device; a dismissed prompt says nothing.
            if reason is not None and not isinstance(reason, Refused):
                self.failed.emit(f"{_('The data could not be erased')}: {reason}")

        self._privileged(self, [FACTORY_RESET_HELPER, "schedule"], done)
