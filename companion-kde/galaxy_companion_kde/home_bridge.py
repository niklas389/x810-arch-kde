# SPDX-License-Identifier: MIT
"""Home: how the tablet is doing at a glance, each row leading to the page
with the details, and which device this is (upstream's home_page.py has only
the latter)."""
import os
import shutil

from PySide6.QtCore import Property, Signal

from galaxy_companion import device
from galaxy_companion import system_summary

from . import VERSION, battery_bridge, boot_check, last_sleep
from .background import BackgroundRead
from .i18n import _
from .polling import PolledBridge

REFRESH_MS = 5000
MEMINFO = "/proc/meminfo"
UPTIME = "/proc/uptime"
# Shipped by upstream's package in the hicolor icon theme.
FORM_FACTOR_ICONS = {
    "tablet": "galaxy-companion-tablet",
    "phone": "galaxy-companion-phone",
    "foldable": "galaxy-companion-foldable",
}


def facts():
    """What does not change while the window is open."""
    unknown = _("Unknown")
    return {
        "processor": system_summary.processor() or unknown,
        "memory": system_summary.marketed_memory(system_summary.memory_kib()) or unknown,
        "system": system_summary.os_release().get("PRETTY_NAME") or unknown,
        "kernel": os.uname().release,
    }


def size(count):
    """Bytes as storage and memory are sold."""
    amount = count / 1000**3
    return f"{amount:.0f} GB" if amount >= 100 else f"{amount:.1f} GB"


def memory(path=MEMINFO):
    """(bytes in use, bytes there are), or None."""
    values = {}
    try:
        with open(path, encoding="ascii") as file:
            for line in file:
                name, _colon, rest = line.partition(":")
                values[name] = int(rest.split()[0]) * 1024
        total = values["MemTotal"]
        return total - values["MemAvailable"], total
    except (OSError, ValueError, KeyError, IndexError):
        return None


def uptime(path=UPTIME):
    """Hours since the start, or None."""
    try:
        with open(path, encoding="ascii") as file:
            return float(file.read().split()[0]) / 3600
    except (OSError, ValueError, IndexError):
        return None


def battery_row(snapshot):
    """The Battery page's own words, with the power and the temperature."""
    shown, info = battery_bridge.readings(snapshot), snapshot["info"]
    note = [shown["status"], shown["power"]]
    if info["temperature"] is not None:
        note.append(f"{info['temperature']:.0f} °C")
    return {"value": shown["levelText"], "note": " · ".join(part for part in note if part)}


def rows(fixed, disk_usage=shutil.disk_usage):
    """The lower card; what cannot be read has no row."""
    found = []
    try:
        disk = disk_usage("/")
    except OSError:
        pass
    else:
        found.append((_("Storage"), f"{size(disk.free)} free", f"{size(disk.total)} total"))
    used = memory()
    found.append((_("Memory"), fixed["memory"],
                  f"{size(used[0])} of {size(used[1])} in use" if used is not None else ""))
    hours = uptime()
    if hours is not None:
        found.append((_("Uptime"), last_sleep.duration(hours), ""))
    found += [(_("Processor"), fixed["processor"], ""), (_("System"), fixed["system"], ""),
              (_("Kernel"), fixed["kernel"], ""), ("Galaxy Companion", VERSION, "")]
    return [{"title": title, "value": value, "note": note} for title, value, note in found]


NOTHING = {"value": "", "note": ""}


def read_status(pages, fixed):
    """Everything a refresh shows.  Runs off the GUI thread.  A row of the
    upper card without a value is not shown."""
    battery = sleep = check = NOTHING
    if "battery" in pages:
        snapshot = battery_bridge.read_snapshot()
        battery, sleep = battery_row(snapshot), last_sleep.view(snapshot["sleep"])
    if "encryption" in pages:
        found = boot_check.view(boot_check.read())
        check = {"value": found["summary"],
                 "note": f"Changed: {found['changed']}" if found["changed"] else found["problem"]}
    return {"battery": battery, "sleep": sleep, "check": check, "rows": rows(fixed)}


class HomeBridge(PolledBridge):
    statusChanged = Signal()

    def __init__(self, pages, parent=None):
        super().__init__(REFRESH_MS, parent)
        names = [page["name"] for page in pages]
        profile = device.current()
        self._device = {
            "name": profile.name,
            "model": profile.model,
            "icon": FORM_FACTOR_ICONS.get(profile.form_factor, FORM_FACTOR_ICONS["phone"]),
            "kind": {"tablet": _("Tablet"), "foldable": _("Foldable")}.get(
                profile.form_factor, _("Phone")),
        }
        fixed = facts()
        # Shown until the first reading arrives.
        self._status = {"battery": NOTHING, "sleep": NOTHING, "check": NOTHING,
                        "rows": rows(fixed)}
        self._shows = {"pen": "pen" in names, "keyboard": "keyboard" in names}
        # A home page with no other page beside it explains why it is alone.
        self._empty_note = "" if len(names) > 1 else _(
            "Galaxy Companion did not find an S Pen, a keyboard cover, a vibration "
            "motor or a fingerprint reader on this {device}. A device profile can "
            "describe the hardware it cannot find on its own."
        ).format(device=profile.name)
        self._reader = BackgroundRead(lambda: read_status(names, fixed), self)
        self._reader.finished.connect(self._show)

    def refresh(self):
        self._reader.start()

    def _show(self, status):
        if status != self._status:
            self._status = status
            self.statusChanged.emit()

    @Property("QVariantMap", constant=True)
    def device(self):
        return self._device

    @Property("QVariantMap", notify=statusChanged)
    def status(self):
        return self._status

    @Property("QVariantMap", constant=True)
    def shows(self):
        """The rows of the upper card that other bridges fill."""
        return self._shows

    @Property(str, constant=True)
    def emptyNote(self):
        return self._empty_note
