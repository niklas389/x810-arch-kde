# SPDX-License-Identifier: MIT
"""Brightness from the light sensor: gts9p-auto-brightness of gts9p-device,
a service of the session that Plasma does not have.  Its command keeps the
choice; the running service picks it up by itself."""
import shutil
import subprocess

TOOL = "gts9p-auto-brightness"
TIMEOUT_SECONDS = 5


class AutoBrightness:
    def __init__(self, tool=TOOL, run=subprocess.run):
        self._tool, self._run = tool, run

    def available(self):
        return shutil.which(self._tool) is not None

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

    def enabled(self):
        return self._call("status")[0] == "on"

    def set_enabled(self, wanted):
        """None, or why the choice was not kept."""
        return self._call("on" if wanted else "off")[1]

    def gain(self):
        """The factor the service learned from brightness set by hand: 1.0
        while it has learned none, and for a command that does not say."""
        try:
            return float(self._call("gain")[0])
        except ValueError:
            return 1.0

    def reset(self):
        """Forgets that factor.  None, or why not."""
        return self._call("reset")[1]
