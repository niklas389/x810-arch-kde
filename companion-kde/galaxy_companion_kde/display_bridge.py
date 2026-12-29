# SPDX-License-Identifier: MIT
"""Display & touch: automatic brightness, the screen's refresh rate and its
colours, which upstream does not have, and upstream's touch sensitivity (the System page of
its window.py).  Double tap to wake, on the same page, is the Battery
bridge's: upstream keeps it with the charge settings."""
from PySide6.QtCore import Property, QObject, Signal, Slot

from galaxy_companion import double_tap, touch_sensitivity

from .auto_brightness import AutoBrightness
from .display_colour import DisplayColour
from .display_refresh import DisplayRefresh
from .helper import Refused, run_privileged

# Upstream's battery helper keeps this choice too and applies it at boot.
TOUCH_HELPER = "/usr/libexec/galaxy-companion-charge-limit"
# A learned factor this close to 1 shows as none.
NO_FACTOR = 0.02


def available(colour=None, brightness=None, refresh=None):
    """Whether the page has anything to show."""
    colour = colour if colour is not None else DisplayColour()
    brightness = brightness if brightness is not None else AutoBrightness()
    refresh = refresh if refresh is not None else DisplayRefresh()
    return (touch_sensitivity.available() or double_tap.available()
            or colour.available() or brightness.available() or refresh.available())


def learned_text(gain):
    """What the service learned from brightness set by hand, in words."""
    if abs(gain - 1.0) < NO_FACTOR:
        return "Nothing learned: the built-in levels are in use."
    percent = round(abs(gain - 1.0) * 100)
    if gain > 1.0:
        return f"Learned from your changes: {percent} % brighter than the built-in levels."
    return f"Learned from your changes: {percent} % darker than the built-in levels."


class DisplayBridge(QObject):
    touchSensitivityChanged = Signal()
    displayColourChanged = Signal()
    autoBrightnessChanged = Signal()
    refreshChanged = Signal()
    changeFailed = Signal(str)

    def __init__(self, parent=None, privileged=run_privileged, colour=None, brightness=None,
                 refresh=None):
        super().__init__(parent)
        self._privileged = privileged
        self._colour = colour if colour is not None else DisplayColour()
        self._natural = False
        self._brightness = brightness if brightness is not None else AutoBrightness()
        self._auto_brightness = False
        self._gain = 1.0
        self._refresh = refresh if refresh is not None else DisplayRefresh()
        self._saving = False
        self._features = {"touchSensitivity": touch_sensitivity.available(),
                          "displayColour": self._colour.available(),
                          "autoBrightness": self._brightness.available(),
                          "refreshRate": self._refresh.available()}
        self._touch = {"enabled": touch_sensitivity.available() and touch_sensitivity.enabled(),
                       "busy": False}

    @Property("QVariantMap", constant=True)
    def features(self):
        return self._features

    @Property("QVariantMap", notify=touchSensitivityChanged)
    def touchSensitivity(self):
        return self._touch

    @Slot()
    def sync(self):
        """The page is shown: nothing announces a change made elsewhere."""
        if touch_sensitivity.available() and not self._touch["busy"]:
            self._touch = {"enabled": touch_sensitivity.enabled(), "busy": False}
            self.touchSensitivityChanged.emit()
        if self._features["displayColour"]:
            self._natural = self._colour.natural()
            self.displayColourChanged.emit()
        if self._features["autoBrightness"]:
            self._read_brightness()
        if self._features["refreshRate"]:
            self._saving = self._refresh.saving()
            self.refreshChanged.emit()

    def _read_brightness(self):
        self._auto_brightness = self._brightness.enabled()
        self._gain = self._brightness.gain()
        self.autoBrightnessChanged.emit()

    @Property(bool, notify=autoBrightnessChanged)
    def autoBrightness(self):
        return self._auto_brightness

    @Property(bool, notify=autoBrightnessChanged)
    def brightnessLearned(self):
        """Whether there is something to forget."""
        return abs(self._gain - 1.0) >= NO_FACTOR

    @Property(str, notify=autoBrightnessChanged)
    def brightnessLearnedText(self):
        return learned_text(self._gain)

    @Slot(bool)
    def setAutoBrightness(self, wanted):
        if not self._features["autoBrightness"] or wanted == self._auto_brightness:
            return
        reason = self._brightness.set_enabled(wanted)
        # Whatever happened: show what the service will read.
        self._read_brightness()
        if reason is not None:
            self.changeFailed.emit(reason)

    @Slot()
    def resetAutoBrightness(self):
        """Forgets what the service learned from brightness set by hand."""
        if not self._features["autoBrightness"]:
            return
        reason = self._brightness.reset()
        self._read_brightness()
        if reason is not None:
            self.changeFailed.emit(reason)

    @Property(bool, notify=refreshChanged)
    def savingRefresh(self):
        """60 Hz, in the panel's slower drive, in place of 120 Hz."""
        return self._saving

    @Slot(bool)
    def setSavingRefresh(self, wanted):
        if not self._features["refreshRate"] or wanted == self._saving:
            return
        reason = self._refresh.set_saving(wanted)
        # Whatever happened: show what KWin has now.
        self._saving = self._refresh.saving()
        self.refreshChanged.emit()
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
