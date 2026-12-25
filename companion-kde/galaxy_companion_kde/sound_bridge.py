# SPDX-License-Identifier: MIT
"""Sound: the speaker equalizer, with presets as in One UI (upstream's
sound_page.py).

Picking a preset or moving a band changes the speakers at once and is kept
for the next login in ~/.config/gts9p-audio/equalizer.json, both through
upstream's equalizer module.  Moving a band switches to Custom, starting from
what was playing.
"""
from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from galaxy_companion import device
from galaxy_companion import equalizer

from .i18n import _

# How often a dragged slider updates the speakers and the saved file.
APPLY_INTERVAL_MS = 60
STEP_DB = 0.5


def presets():
    """Shown in this order; the keys are equalizer.CHOICES."""
    titles = {
        "balanced": (_("Balanced"), _("The speakers as tuned for this tablet")),
        "bass-boost": (_("Bass boost"), _("More low end")),
        "smooth": (_("Smooth"), _("Warmer, with softer highs")),
        "dynamic": (_("Dynamic"), _("Deeper bass and brighter highs")),
        "clear": (_("Clear"), _("Voices and detail brought forward")),
        "treble-boost": (_("Treble boost"), _("More high end")),
        "custom": (_("Custom"), _("Set each band yourself")),
    }
    return [{"key": key, "title": titles[key][0], "subtitle": titles[key][1]}
            for key in equalizer.CHOICES]


def band_label(frequency):
    return f"{frequency // 1000}k" if frequency >= 1000 else str(frequency)


class SoundBridge(QObject):
    changed = Signal()
    saveFailed = Signal(str)
    appliesLiveChanged = Signal()

    def __init__(self, parent=None, applier=equalizer.apply):
        super().__init__(parent)
        self._applier = applier
        self._applies_live = True
        self._settings = equalizer.load()
        self._presets = presets()
        self._bands = [{"label": band_label(frequency), "name": f"{frequency} Hz"}
                       for frequency in equalizer.FREQUENCIES]
        self._commit_timer = QTimer(self, interval=APPLY_INTERVAL_MS, singleShot=True)
        self._commit_timer.timeout.connect(self._commit)

    @Property(bool, constant=True)
    def equalizerAvailable(self):
        return equalizer.available()

    @Property(bool, constant=True)
    def vibrationAvailable(self):
        """The device vibrates: the page has the vibration settings too."""
        return device.current().has("haptics")

    @Property("QVariantList", constant=True)
    def presets(self):
        return self._presets

    @Property("QVariantList", constant=True)
    def bands(self):
        return self._bands

    @Property(float, constant=True)
    def minimumDb(self):
        return equalizer.MIN_DB

    @Property(float, constant=True)
    def maximumDb(self):
        return equalizer.MAX_DB

    @Property(float, constant=True)
    def stepDb(self):
        return STEP_DB

    @Property(str, notify=changed)
    def preset(self):
        return self._settings.preset

    @Property("QVariantList", notify=changed)
    def gains(self):
        return list(self._settings.gains)

    @Property(bool, notify=appliesLiveChanged)
    def appliesLive(self):
        """False once pw-cli could not be started: the saved choice then only
        takes effect when the speakers' sink next starts."""
        return self._applies_live

    @Slot()
    def reload(self):
        """Show the saved choice (another window may have changed it)."""
        self._settings = equalizer.load()
        self.changed.emit()

    @Slot(str)
    def selectPreset(self, key):
        if key not in equalizer.CHOICES or key == self._settings.preset:
            return
        self._settings.preset = key
        self.changed.emit()
        self._commit()

    @Slot(int, float)
    def setBand(self, index, gain):
        gains = list(self._settings.gains)
        gains[index] = equalizer.clamp(gain)
        self._settings.custom = tuple(gains)
        self._settings.preset = equalizer.CUSTOM
        self.changed.emit()
        # While dragging, update the speakers a few times a second rather
        # than for every step.
        if not self._commit_timer.isActive():
            self._commit_timer.start()

    def _commit(self):
        try:
            equalizer.save(self._settings)
        except OSError as error:
            self.saveFailed.emit(str(error))
        applied = self._applier(self._settings.gains)
        if applied != self._applies_live:
            self._applies_live = applied
            self.appliesLiveChanged.emit()
