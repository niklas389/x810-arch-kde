# SPDX-License-Identifier: MIT
"""System: the torch, what the hardware buttons do and USB data (upstream's
flashlight_page.py and the System page of its window.py).  That page's touch
sensitivity is on Display & touch (display_bridge.py)."""
import time

from gi.repository import GLib
from PySide6.QtCore import Property, QObject, Signal, Slot

from galaxy_companion import device, flashlight, usb_data
from galaxy_companion.hardware import ApiInterface

from .helper import Refused, run_privileged
from .i18n import _

# While the slider is dragged it stays where the finger is and does not
# follow the replies to its own earlier positions.
SLIDER_HOLD_SECONDS = 0.5


def buttons():
    """(settings key, title, subtitle) of upstream's HARDWARE_BUTTONS."""
    twice = _("Waits a moment after one press to tell it from two.")
    repeat = _("Holding no longer repeats the key while this is set.")
    rows = (
        ("button-power-double", _("Power: double press"), twice),
        ("button-power-hold", _("Power: press and hold"),
         _("Do nothing keeps asking whether to shut down.")),
        ("button-volume-up-double", _("Volume up: double press"), twice),
        ("button-volume-up-hold", _("Volume up: press and hold"), repeat),
        ("button-volume-down-double", _("Volume down: double press"), twice),
        ("button-volume-down-hold", _("Volume down: press and hold"), repeat),
    )
    return [{"setting": setting, "title": title, "subtitle": subtitle}
            for setting, title, subtitle in rows]


class SystemBridge(QObject):
    flashlightChanged = Signal()
    usbDataChanged = Signal()
    changeFailed = Signal(str)

    def __init__(self, parent=None, privileged=run_privileged, api=None):
        super().__init__(parent)
        self._privileged = privileged
        has_flashlight = device.current().has("flashlight") and flashlight.available()
        self._features = {"flashlight": has_flashlight, "usbData": usb_data.available(),
                          "buttons": buttons()}
        self._flashlight = {"on": False, "level": flashlight.DEFAULT_LEVEL}
        self._moved_at = 0.0
        self._usb_data = {"enabled": usb_data.enabled(), "busy": False}
        # The service's torch, so that a tile or a button action shows here at
        # once; without the service the LED is driven as the service does it.
        self._api = None
        if has_flashlight:
            self._api = api if api is not None else ApiInterface("Flashlight1")
            self._api.connect("changed", lambda *_args: self.syncFlashlight())

    @Property("QVariantMap", constant=True)
    def features(self):
        return self._features

    @Property("QVariantMap", notify=flashlightChanged)
    def flashlight(self):
        return self._flashlight

    @Property("QVariantMap", notify=usbDataChanged)
    def usbData(self):
        return self._usb_data

    @Slot()
    def sync(self):
        """The page is shown: nothing announces a change made elsewhere."""
        self.syncFlashlight()
        self._usb_data = {**self._usb_data, "enabled": usb_data.enabled()}
        self.usbDataChanged.emit()

    @Slot()
    def syncFlashlight(self):
        if self._api is None:
            return
        if self._api.connected:
            current, preferred = self._api.get("Level", 0), self._api.get("PreferredLevel", 255)
        else:
            current, preferred = flashlight.level(), flashlight.stored_level()
        level = self._flashlight["level"]
        if time.monotonic() - self._moved_at > SLIDER_HOLD_SECONDS:
            level = current or preferred
        self._flashlight = {"on": current > 0, "level": level}
        self.flashlightChanged.emit()

    def _light(self, level):
        self._moved_at = time.monotonic()
        if self._api.connected:
            self._api.call("SetLevel", GLib.Variant("(u)", (level,)), self._lit)
            return
        try:
            flashlight.set_level(level)
        except OSError as error:
            self.changeFailed.emit(str(error))
        self.syncFlashlight()

    def _lit(self, error):
        if error:
            self.changeFailed.emit(error)
            self.syncFlashlight()

    @Slot(bool)
    def setFlashlightOn(self, on):
        self._light(self._flashlight["level"] if on else 0)

    @Slot(int)
    def setFlashlightLevel(self, level):
        self._flashlight = {**self._flashlight, "level": level}
        if self._flashlight["on"]:
            self._light(level)

    @Slot(bool)
    def setUsbData(self, wanted):
        if wanted == usb_data.enabled() or self._usb_data["busy"]:
            return
        self._usb_data = {"enabled": wanted, "busy": True}
        self.usbDataChanged.emit()

        def done(reason):
            # Whatever happened, a dismissed prompt included: show the truth.
            self._usb_data = {"enabled": usb_data.enabled(), "busy": False}
            self.usbDataChanged.emit()
            if reason is not None and not isinstance(reason, Refused):
                self.changeFailed.emit(reason)

        self._privileged(self, [usb_data.HELPER, "on" if wanted else "off"], done)
