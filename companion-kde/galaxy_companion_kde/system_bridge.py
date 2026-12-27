# SPDX-License-Identifier: MIT
"""System: the torch, what the hardware buttons do, touch sensitivity and USB
data (upstream's flashlight_page.py and the System page of its window.py),
and the screen's colours, which upstream does not have."""
import time

from gi.repository import GLib
from PySide6.QtCore import Property, QObject, Signal, Slot

from galaxy_companion import device, flashlight, touch_sensitivity, usb_data
from galaxy_companion.hardware import ApiInterface

from .auto_brightness import AutoBrightness
from .display_colour import DisplayColour
from .helper import Refused, run_privileged
from .i18n import _

# While the slider is dragged it stays where the finger is and does not
# follow the replies to its own earlier positions.
SLIDER_HOLD_SECONDS = 0.5
# Upstream's battery helper keeps this choice too and applies it at boot.
TOUCH_HELPER = "/usr/libexec/galaxy-companion-charge-limit"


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
    touchSensitivityChanged = Signal()
    displayColourChanged = Signal()
    autoBrightnessChanged = Signal()
    changeFailed = Signal(str)

    def __init__(self, parent=None, privileged=run_privileged, api=None, colour=None,
                 brightness=None):
        super().__init__(parent)
        self._privileged = privileged
        self._colour = colour if colour is not None else DisplayColour()
        self._natural = False
        self._brightness = brightness if brightness is not None else AutoBrightness()
        self._auto_brightness = False
        has_flashlight = device.current().has("flashlight") and flashlight.available()
        self._features = {"flashlight": has_flashlight, "usbData": usb_data.available(),
                          "touchSensitivity": touch_sensitivity.available(), "buttons": buttons(),
                          "displayColour": self._colour.available(),
                          "autoBrightness": self._brightness.available()}
        self._touch = {"enabled": touch_sensitivity.available() and touch_sensitivity.enabled(),
                       "busy": False}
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

    @Property("QVariantMap", notify=touchSensitivityChanged)
    def touchSensitivity(self):
        return self._touch

    @Slot()
    def sync(self):
        """The page is shown: nothing announces a change made elsewhere."""
        self.syncFlashlight()
        if touch_sensitivity.available() and not self._touch["busy"]:
            self._touch = {"enabled": touch_sensitivity.enabled(), "busy": False}
            self.touchSensitivityChanged.emit()
        self._usb_data = {**self._usb_data, "enabled": usb_data.enabled()}
        self.usbDataChanged.emit()
        if self._features["displayColour"]:
            self._natural = self._colour.natural()
            self.displayColourChanged.emit()
        if self._features["autoBrightness"]:
            self._auto_brightness = self._brightness.enabled()
            self.autoBrightnessChanged.emit()

    @Property(bool, notify=autoBrightnessChanged)
    def autoBrightness(self):
        return self._auto_brightness

    @Slot(bool)
    def setAutoBrightness(self, wanted):
        if not self._features["autoBrightness"] or wanted == self._auto_brightness:
            return
        reason = self._brightness.set_enabled(wanted)
        # Whatever happened: show what the service will read.
        self._auto_brightness = self._brightness.enabled()
        self.autoBrightnessChanged.emit()
        if reason is not None:
            self.changeFailed.emit(reason)

    @Property(bool, notify=displayColourChanged)
    def naturalColours(self):
        return self._natural

    @Slot(bool)
    def setNaturalColours(self, wanted):
        if not self._features["displayColour"] or wanted == self._natural:
            return
        reason = self._colour.set_natural(wanted)
        # Whatever happened: show what KWin has now.
        self._natural = self._colour.natural()
        self.displayColourChanged.emit()
        if reason is not None:
            self.changeFailed.emit(reason)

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

    @Slot(bool)
    def setTouchSensitivity(self, wanted):
        if not touch_sensitivity.available() or self._touch["busy"] or wanted == touch_sensitivity.enabled():
            return
        self._touch = {"enabled": wanted, "busy": True}
        self.touchSensitivityChanged.emit()

        def done(reason):
            # Whatever happened, a dismissed prompt included: show the truth.
            self._touch = {"enabled": touch_sensitivity.enabled(), "busy": False}
            self.touchSensitivityChanged.emit()
            if reason is not None and not isinstance(reason, Refused):
                self.changeFailed.emit(reason)

        self._privileged(self, [TOUCH_HELPER, "touch-sensitivity", "on" if wanted else "off"],
                         done)
