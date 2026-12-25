# SPDX-License-Identifier: MIT
"""The built-in screen's colours: the panel as it is (what One UI calls
Vivid) or the profile gts9p-display-calibration builds on the tablet from
Samsung's Natural tuning.  Upstream has nothing for this; the switching is
that package's command, which asks KWin through kscreen-doctor."""
import os
import shutil
import subprocess

TOOL = "gts9p-display-calibration"
PROFILE = "/var/lib/gts9p-display/panel-natural.icc"
TIMEOUT_SECONDS = 5


class DisplayColour:
    def __init__(self, tool=TOOL, profile=PROFILE, run=subprocess.run):
        self._tool, self._profile, self._run = tool, profile, run

    def available(self):
        return shutil.which(self._tool) is not None and os.access(self._profile, os.R_OK)

    def _call(self, argument):
        """(output, error text or None)."""
        try:
            done = self._run([self._tool, argument], capture_output=True, text=True,
                             timeout=TIMEOUT_SECONDS, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            return "", str(error)
        if done.returncode != 0:
            return "", (done.stderr or done.stdout).strip() or f"{self._tool} {argument} failed"
        return done.stdout.strip(), None

    def natural(self):
        return self._call("status")[0] == "on"

    def set_natural(self, wanted):
        """None, or why KWin did not take the change."""
        return self._call("on" if wanted else "off")[1]
