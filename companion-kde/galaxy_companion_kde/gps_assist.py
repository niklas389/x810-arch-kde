# SPDX-License-Identifier: MIT
"""Where GPS gets its satellite data (A-GPS).  gts9p-gnss-assist of gts9p-device
downloads it and keeps the choice; it is changed through pkexec without a
password.  A server of one's own is set on the command line only."""
import os

from PySide6.QtCore import QDateTime, QLocale

HELPER = "/usr/libexec/gts9p-gnss-assist"
CHOICE = "/etc/gts9p/gnss-assist"
ORBITS = "/var/lib/gts9p-gnss-assist/orbits.bin"
# In the order the page lists them; the first is what the helper takes without
# a saved choice.
GRAPHENEOS, QUALCOMM, OFF = CHOICES = ("grapheneos", "qualcomm", "off")


class GpsAssist:
    def __init__(self, helper=HELPER, choice=CHOICE, orbits=ORBITS):
        self.helper, self._choice, self._orbits = helper, choice, orbits

    def available(self):
        return os.path.exists(self.helper)

    def choice(self):
        """One of CHOICES, or the address of one's own server."""
        try:
            with open(self._choice, encoding="ascii", errors="replace") as file:
                saved = file.readline().strip()
        except OSError:
            return GRAPHENEOS
        return saved if saved in CHOICES or saved.startswith("https://") else OFF

    def updated(self):
        try:
            when = int(os.stat(self._orbits).st_mtime)
        except OSError:
            return "Not yet"
        return QLocale().toString(QDateTime.fromSecsSinceEpoch(when),
                                  QLocale.FormatType.ShortFormat)
