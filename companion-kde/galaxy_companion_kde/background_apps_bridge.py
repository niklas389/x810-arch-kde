# SPDX-License-Identifier: MIT
"""Background apps: which applications stand still while the screen is off.
Ours; the session service gts9p-app-freeze does it (app_freeze.py)."""
import os

from gi.repository import GioUnix
from PySide6.QtCore import Property, Signal, Slot

from . import app_freeze
from .background import BackgroundRead
from .polling import PolledBridge

SERVICE = "/usr/libexec/gts9p-app-freeze"
REFRESH_MS = 3000
# This window would be frozen in the middle of its own page.
NOT_OFFERED = ("galaxy-companion-kde", "io.github.agcarbajo.GalaxyCompanion")


def available():
    return os.access(SERVICE, os.X_OK)


def describe(app):
    """{"id", "name", "icon"} of a desktop file, or None for one that is not
    there or not shown to people."""
    try:
        entry = GioUnix.DesktopAppInfo.new(app + ".desktop")
    except TypeError:
        return None
    if entry is None or not entry.should_show():
        return None
    icon = entry.get_icon()
    return {"id": app, "name": entry.get_display_name(),
            "icon": icon.to_string() if icon is not None else "application-x-executable"}


def running(manager=None):
    """The names of the applications that run now, noted for later."""
    units = (manager or app_freeze.Manager()).units()
    app_freeze.remember(units)
    return {app for unit in units for app in app_freeze.app_ids(unit)}


def listed(choice, present, before, details=describe):
    """The rows of the page: what runs, what ran `before`, and what was chosen."""
    rows = []
    for app in set(present) | set(before) | set(choice["apps"]):
        row = None if app in NOT_OFFERED else details(app)
        if row is not None:
            rows.append({**row, "running": app in present, "chosen": app in choice["apps"]})
    return sorted(rows, key=lambda row: (row["name"].casefold(), row["id"]))


class BackgroundAppsBridge(PolledBridge):
    changed = Signal()
    changeFailed = Signal(str)

    def __init__(self, parent=None, present=running, details=describe):
        super().__init__(REFRESH_MS, parent)
        self._details = details
        self._present = set()
        self._choice = app_freeze.load()
        self._rows = []
        self._read = BackgroundRead(present, self)
        self._read.finished.connect(self._show)

    def refresh(self):
        self._read.start()

    def _show(self, present=None):
        if present is not None:
            self._present = present
        self._choice = app_freeze.load()
        rows = listed(self._choice, self._present, app_freeze.seen(), self._details)
        # Unchanged rows are not built anew under the finger every time.
        if present is None or rows != self._rows:
            self._rows = rows
            self.changed.emit()

    @Property(bool, notify=changed)
    def enabled(self):
        return self._choice["enabled"]

    @Property("QVariantList", notify=changed)
    def apps(self):
        return self._rows

    def _keep(self, choice):
        try:
            app_freeze.save(choice)
        except OSError as error:
            self.changeFailed.emit(f"The choice could not be saved: {error.strerror}")
        # Whatever happened: show what the service will read.
        self._show()

    @Slot(bool)
    def setEnabled(self, wanted):
        self._keep({**app_freeze.load(), "enabled": wanted})

    @Slot(str, bool)
    def choose(self, app, wanted):
        choice = app_freeze.load()
        apps = [name for name in choice["apps"] if name != app] + ([app] if wanted else [])
        self._keep({**choice, "apps": apps})
