# SPDX-License-Identifier: MIT
"""Developer: USB and wireless debugging over adb (upstream's
developer_page.py; its speaker group is on the Sound page).

Upstream also has a switch for what the kernel calls deep sleep.  It is left
out: what the kernel calls light sleep already takes the whole processor to
its deepest state here, and the other mode saves nothing more and has failed
to wake.  Where it was switched on before, the page offers the way back."""
from PySide6.QtCore import Property, Signal, Slot

from galaxy_companion import adb, device, sleep_mode

from .background import BackgroundRead
from .helper import run_privileged
from .i18n import _
from .polling import PolledBridge

REFRESH_MS = 5000


def read_debugging(user):
    settings = adb.read_settings(user)
    count = adb.approved_count(adb.keys_path(user))
    if not count:
        approved = _("No computer is always allowed")
    elif count == 1:
        approved = _("1 computer always allowed")
    else:
        approved = _("{count} computers always allowed").format(count=count)
    addresses = adb.wireless_addresses() if settings["tcp"] else []
    if not (settings["usb"] or settings["tcp"]):
        daemon = _("Off")
    else:
        daemon = _("Running") if adb.active(user) else _("Not running")
    return {
        "usb": settings["usb"],
        "wireless": settings["tcp"],
        "approved": approved,
        "addresses": ("\n".join(f"{address}:{adb.PORT}" for address in addresses)
                      or _("Not connected")),
        "daemon": daemon,
    }


def read_sleep():
    return {"deepSleep": sleep_mode.deep_allowed() or sleep_mode.in_use() == sleep_mode.DEEP}


# Shown until the first reading arrives.
NO_STATE = {"usb": False, "wireless": False, "approved": "", "addresses": "", "daemon": "",
            "deepSleep": False}


class DeveloperBridge(PolledBridge):
    stateChanged = Signal()
    busyChanged = Signal()
    changeFailed = Signal(str)
    readFailed = Signal(str)

    def __init__(self, parent=None, privileged=run_privileged):
        super().__init__(REFRESH_MS, parent)
        has = device.current().has
        self._privileged = privileged
        self._user = adb.current_user()
        self._debugging = has("adb") and adb.available()
        self._sleep = has("sleep-mode") and sleep_mode.available()
        self._features = {
            "debugging": self._debugging,
            "usbSupported": self._debugging and adb.usb_supported(),
            "wirelessBody": _(
                "Wireless debugging is intended for development purposes only. While it "
                "is on, computers on the same network can ask to connect to this device "
                "on port {port}. Each one still has to be allowed on this screen, and the "
                "connection is not encrypted, so use it only on a network you trust."
            ).format(port=adb.PORT),
        }
        self._state = NO_STATE
        self._busy = False
        self._reader = BackgroundRead(self._read, self)
        self._reader.finished.connect(self._show)
        self._reader.failed.connect(self.readFailed)

    def _read(self):
        state = dict(NO_STATE)
        if self._debugging:
            state.update(read_debugging(self._user))
        if self._sleep:
            state.update(read_sleep())
        return state

    def _show(self, state):
        # A reading that was out while a change began says the old state.
        if not self._busy:
            self._state = state
            self.stateChanged.emit()

    @Property("QVariantMap", constant=True)
    def features(self):
        return self._features

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        return self._state

    @Property(bool, notify=busyChanged)
    def busy(self):
        """A helper is running: the switches wait for it."""
        return self._busy

    @Slot()
    def refresh(self):
        """Also what puts a switch back after its question was answered no."""
        if not self._busy:
            self._reader.start()
            self.stateChanged.emit()

    def _run(self, helper, arguments, failure):
        self._busy = True
        self.busyChanged.emit()

        def done(reason):
            self._busy = False
            self.busyChanged.emit()
            if reason is not None:
                self.changeFailed.emit(f"{failure}: {reason}")
            self.refresh()

        self._privileged(self, [helper, *arguments], done)

    @Slot(bool, bool)
    def setDebugging(self, usb, wireless):
        self._run(adb.HELPER, ["set", "1" if usb else "0", "1" if wireless else "0"],
                  _("Debugging could not be changed"))

    @Slot()
    def revoke(self):
        failure = _("Debugging could not be changed")
        try:
            adb.forget_keys(adb.keys_path(self._user))
        except OSError as error:
            self.changeFailed.emit(f"{failure}: {error}")
            return
        # Computers already connected keep their session until adbd restarts.
        self._run(adb.HELPER, ["restart"], failure)

    @Slot()
    def useNormalSleep(self):
        self._run(sleep_mode.HELPER, ["set", "light"],
                  _("Sleep mode could not be changed"))
