# SPDX-License-Identifier: MIT
"""The speakers' DSP protection: whether the amplifiers use this tablet's
factory calibration (the Speaker protection group of upstream's
developer_page.py).  Read-only.
"""
from PySide6.QtCore import Property, Signal

from galaxy_companion import speaker_protection

from .background import BackgroundRead
from .i18n import _
from .polling import PolledBridge

REFRESH_MS = 5000


def read():
    """Runs off the GUI thread: the live part asks amixer nine times."""
    return speaker_protection.read_status(), speaker_protection.read_live()


def report(status, live):
    """What the group shows for one reading."""
    state, detail = speaker_protection.summarise(status, live)
    label, subtitle = {
        speaker_protection.WORKING: (_("Working"), _("Applied on all four speakers")),
        speaker_protection.PENDING: (_("Loaded"), _("Confirmed once some sound has played")),
        speaker_protection.DEFAULT: (_("Not applied"),
                                     _("The firmware is using its default calibration: "
                                       "{speakers}").format(speakers=detail)),
        speaker_protection.NOT_FOUND: (_("Not found"),
                                       _("No factory calibration on this tablet; "
                                         "the speakers stay unprotected and capped")),
        speaker_protection.IMPLAUSIBLE: (_("Not plausible"),
                                         _("{detail}; the speakers stay unprotected "
                                           "and capped").format(detail=detail)),
        speaker_protection.NOT_RUNNING: (_("Not running"), detail),
    }[state]
    speakers = []
    # One row for each amplifier, only while the service has loaded them.
    if status is not None and status.get("state") == "active":
        titles = (_("Rear left speaker"), _("Front left speaker"),
                  _("Rear right speaker"), _("Front right speaker"))
        for amp, title in zip(speaker_protection.AMPS, titles):
            values = live.get(amp, {})
            set_status, selected = values.get("set_status"), values.get("r_selected")
            speakers.append({
                "title": title,
                "value": {2: _("Applied"), 1: _("Default"), 0: _("Not yet confirmed")}.get(
                    set_status, _("Unknown")),
                "subtitle": (_("Resistance code {value}").format(value=selected)
                             if set_status == 2 and selected else ""),
            })
    return {"label": label, "subtitle": subtitle, "speakers": speakers}


class SpeakerProtectionBridge(PolledBridge):
    reportChanged = Signal()
    readFailed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(REFRESH_MS, parent)
        self._report = {"label": "", "subtitle": "", "speakers": []}
        self._reader = BackgroundRead(read, self)
        self._reader.finished.connect(self._show)
        self._reader.failed.connect(self.readFailed)

    @Property(bool, constant=True)
    def available(self):
        return speaker_protection.available()

    @Property("QVariantMap", notify=reportChanged)
    def report(self):
        return self._report

    def refresh(self):
        self._reader.start()

    def _show(self, reading):
        self._report = report(*reading)
        self.reportChanged.emit()
