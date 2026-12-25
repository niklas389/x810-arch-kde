# SPDX-License-Identifier: MIT
"""Upstream's session service (galaxy-companion-hardware), which owns the
S Pen, the cover keyboard and the hardware buttons.

Reached through upstream's own client; starting the window starts the
service by D-Bus activation, as upstream's window does.
"""
from dataclasses import asdict

from PySide6.QtCore import Property, QObject, QTimer, Signal

from galaxy_companion.hardware import HardwareClient

# How long the service may take to start before the pages say it is missing.
START_MS = 3000


class HardwareService(QObject):
    changed = Signal()

    def __init__(self, parent=None, client=None):
        super().__init__(parent)
        self.client = client if client is not None else HardwareClient()
        self._watching_owner = False
        self._started = False
        self.client.connect("state-changed", self._state_changed)
        QTimer.singleShot(START_MS, self._start_time_over)

    def _start_time_over(self):
        self._started = True
        self.changed.emit()

    def _state_changed(self, *_args):
        # The proxy exists from the first state on; the service may still
        # stop and start under it.
        if not self._watching_owner and self.client.proxy is not None:
            self._watching_owner = True
            self.client.proxy.connect("notify::g-name-owner", self._state_changed)
        self.changed.emit()

    @Property(bool, notify=changed)
    def running(self):
        proxy = self.client.proxy
        return proxy is not None and proxy.get_name_owner() is not None

    @Property(bool, notify=changed)
    def missing(self):
        """The service is not running, and had its time to start."""
        return self._started and not self.running

    @Property("QVariantMap", notify=changed)
    def state(self):
        return asdict(self.client.state)
