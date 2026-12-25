# SPDX-License-Identifier: MIT
"""Blocking reads (sysfs, amixer, D-Bus) kept off the GUI thread."""
from PySide6.QtCore import QObject, QThreadPool, Signal


class BackgroundRead(QObject):
    """Runs `function` on a pool thread; `finished` delivers its result to the
    GUI thread, `failed` the reason when it raised.  One run at a time: a
    start while the last run is still out is dropped, so a slow read cannot
    pile up behind a timer."""

    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, function, parent=None):
        super().__init__(parent)
        self._function = function
        self._running = False
        self.finished.connect(self._done)
        self.failed.connect(self._done)

    def start(self):
        if self._running:
            return
        self._running = True
        QThreadPool.globalInstance().start(self._run)

    def _run(self):
        try:
            result = self._function()
        except Exception as error:  # reported to the user by the receiver
            outcome, value = self.failed, f"{type(error).__name__}: {error}"
        else:
            outcome, value = self.finished, result
        try:
            outcome.emit(value)
        except RuntimeError:
            pass  # the bridge was destroyed while the read was out

    def _done(self, _result):
        self._running = False
