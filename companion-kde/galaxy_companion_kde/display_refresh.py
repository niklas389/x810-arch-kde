# SPDX-License-Identifier: MIT
"""The built-in screen's refresh rate: 120 Hz, or 60 Hz, at which the panel
runs in its own slower drive and the tablet draws about 0.6 W less (seen on
a still picture, linux-gts9p 7.4.0-34 on).  Upstream has an idle service for
Mutter instead.  The rate is a mode of the output; KWin is asked through
kscreen-doctor and keeps the choice, as it does for System Settings."""
import json
import shutil
import subprocess

TOOL = "kscreen-doctor"
OUTPUT = "DSI-1"
FULL, SAVING = 120, 60
TIMEOUT_SECONDS = 5


class DisplayRefresh:
    def __init__(self, tool=TOOL, output=OUTPUT, run=subprocess.run, which=shutil.which):
        self._tool, self._output, self._run, self._which = tool, output, run, which

    def _call(self, argument):
        """(output, error text or None)."""
        try:
            done = self._run([self._tool, argument], capture_output=True, text=True,
                             timeout=TIMEOUT_SECONDS, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            return "", str(error)
        if done.returncode != 0:
            return "", (done.stderr or done.stdout).strip() or f"{self._tool} {argument} failed"
        return done.stdout, None

    def _modes(self):
        """(the current rate, {rate: mode id} at the current size), or None
        without the screen."""
        if self._which(self._tool) is None:
            return None
        text, error = self._call("-j")
        if error is not None:
            return None
        try:
            outputs = json.loads(text)["outputs"]
            screen = next(o for o in outputs if o["name"] == self._output and o["enabled"])
            modes = {str(mode["id"]): mode for mode in screen["modes"]}
            current = modes[str(screen["currentModeId"])]
            rates = {round(mode["refreshRate"]): mode_id for mode_id, mode in modes.items()
                     if mode["size"] == current["size"]}
            return round(current["refreshRate"]), rates
        except (ValueError, KeyError, TypeError, StopIteration):
            return None

    def available(self):
        found = self._modes()
        return found is not None and FULL in found[1] and SAVING in found[1]

    def saving(self):
        """Whether the screen runs at 60 Hz or less."""
        found = self._modes()
        return found is not None and found[0] <= SAVING

    def set_saving(self, wanted):
        """None, or why KWin did not take the change."""
        found = self._modes()
        rate = SAVING if wanted else FULL
        if found is None or rate not in found[1]:
            return f"This screen doesn't support {rate} Hz."
        return self._call(f"output.{self._output}.mode.{found[1][rate]}")[1]
