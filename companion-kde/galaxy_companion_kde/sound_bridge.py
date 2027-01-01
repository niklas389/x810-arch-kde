# SPDX-License-Identifier: MIT
"""Sound: how the speakers sound, as one of upstream's presets (its
sound_page.py).

Balanced adds nothing to Samsung's tuning for this tablet.  The others are
upstream's own, shaped by ear on top of it, not taken from One UI.  Picking
one changes the speakers at once and is kept for the next login in
~/.config/gts9p-audio/equalizer.json, both through upstream's equalizer
module.  Upstream's eight bands to set by hand are left out on purpose
(owner, 2027-01-01); a choice made with them plays until a preset is picked.
"""
from PySide6.QtCore import Property, QObject, Signal, Slot

from galaxy_companion import device
from galaxy_companion import equalizer

from .i18n import _


def presets():
    """Shown in this order; the keys are equalizer.PRESETS."""
    titles = {
        "balanced": (_("Balanced"), "Samsung's original sound tuning"),
        "bass-boost": (_("Bass boost"), _("More low end")),
        "smooth": (_("Smooth"), _("Warmer, with softer highs")),
        "dynamic": (_("Dynamic"), _("Deeper bass and brighter highs")),
        "clear": (_("Clear"), _("Voices and detail brought forward")),
        "treble-boost": (_("Treble boost"), _("More high end")),
    }
    return [{"key": key, "title": titles[key][0], "subtitle": titles[key][1]}
            for key in equalizer.PRESETS]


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

    @Property(str, notify=changed)
    def preset(self):
        return self._settings.preset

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
        if key not in equalizer.PRESETS or key == self._settings.preset:
            return
        self._settings.preset = key
        self.changed.emit()
        self._commit()

    def _commit(self):
        try:
            equalizer.save(self._settings)
        except OSError as error:
            self.saveFailed.emit(str(error))
        applied = self._applier(self._settings.gains)
        if applied != self._applies_live:
            self._applies_live = applied
            self.appliesLiveChanged.emit()
