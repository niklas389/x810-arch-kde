# SPDX-License-Identifier: MIT
"""When the screen goes to 60 Hz by itself, on a still picture: at every
brightness, only when it is bright, or never.  Kernel and panel do it
(linux-gts9p); gts9p-still-rate of gts9p-device keeps the choice and applies
it, through pkexec without a password.

Without the colour table measured on the tablet the panel's 60 Hz drive shows
other colours, so there is no choice then."""
import os

HELPER = "/usr/libexec/gts9p-still-rate"
DIRECTORY = "/var/lib/gts9p-display"
LIMIT = "/sys/module/panel_samsung_ana38407/parameters/idle_min_brightness"
# In the order the page lists them; BRIGHT is what the helper takes without a
# saved choice.
ALL, BRIGHT, OFF = CHOICES = ("all", "bright", "off")


class DisplayStill:
    def __init__(self, helper=HELPER, directory=DIRECTORY, limit=LIMIT):
        self.helper, self._limit = helper, limit
        self._table = os.path.join(directory, "idle-correction.bin")
        self._choice = os.path.join(directory, "still-rate")

    def available(self):
        return all(os.path.exists(path) for path in (self.helper, self._table, self._limit))

    def choice(self):
        try:
            with open(self._choice, encoding="ascii", errors="replace") as file:
                saved = file.readline().strip()
        except OSError:
            return BRIGHT
        return saved if saved in CHOICES else BRIGHT
