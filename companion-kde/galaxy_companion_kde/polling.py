# SPDX-License-Identifier: MIT
"""Bridges whose page shows live readings while it is on screen."""
from PySide6.QtCore import Property, QObject, QTimer, Signal


class PolledBridge(QObject):
    """Calls refresh() when the page appears and every `interval_ms` until it
    goes: the page sets `active` to its own visibility, as the GTK pages
    start and stop their timers on map and unmap."""

    activeChanged = Signal()

    def __init__(self, interval_ms, parent=None):
        super().__init__(parent)
        self._timer = QTimer(self, interval=interval_ms)
        self._timer.timeout.connect(self.refresh)

    def refresh(self):
        raise NotImplementedError

    def _active(self):
        return self._timer.isActive()

    def _set_active(self, active):
        if active == self._timer.isActive():
            return
        if active:
            self.refresh()
            self._timer.start()
        else:
            self._timer.stop()
        self.activeChanged.emit()

    active = Property(bool, _active, _set_active, notify=activeChanged)
