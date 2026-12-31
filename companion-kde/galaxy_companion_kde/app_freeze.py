# SPDX-License-Identifier: MIT
"""Applications that stand still while the screen is off.

The session service (gts9p-app-freeze) and the window's page share this file.
It needs no Qt: the service imports nothing else of this package.

An application is a unit of the user's systemd manager, app-NAME….  systemd
freezes and thaws it; nothing is sent to the application itself, and systemd
thaws it by itself when it has to be stopped.  One that is doing something is
left alone: see Sample.busy() and playing().
"""
import json
import os
from pathlib import Path
import re
import subprocess
import time

GRACE_SECONDS = 30       # dark for this long before anything is looked at
SAMPLE_SECONDS = 10      # how long an application is watched
AGAIN_SECONDS = 30       # until a busy one is watched again
LIT_POLL_SECONDS = 5     # how often the screen is looked at while it is on
SEEN_SECONDS = 60        # how often running applications are noted while it is on
DARK_POLL_SECONDS = 1    # and while something is frozen: the wait at waking

# More than this and it is doing something.  Steam at rest: 4 % of a core,
# 8 KiB/s written, nothing sent or received (2026-12-31).
BUSY_CPU = 0.15          # of one core
BUSY_WRITTEN = 64 * 1024  # bytes a second
BUSY_NETWORK = 16 * 1024

DEFAULT = {"enabled": True, "apps": ["steam"]}
CGROUPS = Path("/sys/fs/cgroup")
PANELS = "/sys/class/drm"


# -- the choice ----------------------------------------------------------------

def config_file():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base, "galaxy-companion-kde", "frozen-apps.json")


def load(path=None):
    """The choice, or the default for a file that is missing or no use."""
    try:
        data = json.loads((path or config_file()).read_text(encoding="utf-8"))
        apps = data["apps"]
        if not isinstance(apps, list) or not all(isinstance(app, str) for app in apps):
            raise ValueError("apps")
        return {"enabled": data["enabled"] is True, "apps": apps}
    except (OSError, ValueError, KeyError, TypeError):
        return {"enabled": DEFAULT["enabled"], "apps": list(DEFAULT["apps"])}


def save(choice, path=None):
    path = path or config_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    # The service and the window both write: each its own new file.
    new = path.with_suffix(f".{os.getpid()}")
    new.write_text(json.dumps(choice, indent=1) + "\n", encoding="utf-8")
    new.replace(path)


# -- applications seen before --------------------------------------------------

def seen_file():
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return Path(base, "galaxy-companion-kde", "seen-apps.json")


def seen(path=None):
    """The applications that have run at some time."""
    try:
        apps = json.loads((path or seen_file()).read_text(encoding="utf-8"))
        return {app for app in apps if isinstance(app, str)} if isinstance(apps, list) else set()
    except (OSError, ValueError):
        return set()


def installed(app):
    """Whether there is a desktop file of that name."""
    places = [os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")]
    places += (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    return any(Path(place, "applications", app + ".desktop").is_file() for place in places if place)


def remember(units, path=None, known=installed):
    """Notes the applications of these units.  It only serves the page's
    list, so a file that cannot be written is no failure."""
    path = path or seen_file()
    before = seen(path)
    new = {app for unit in units for app in app_ids(unit) if app not in before and known(app)}
    if new:
        try:
            save(sorted(before | new), path)
        except OSError:
            pass


# -- applications and their units ----------------------------------------------

def app_ids(unit):
    """The desktop file names a unit can stand for, the likeliest first:
    app[-LAUNCHER]-NAME@RANDOM.service, or …-NAME-RANDOM.scope."""
    name, _dot, kind = unit.rpartition(".")
    if not name.startswith("app-") or kind not in ("service", "scope"):
        return []
    name = name.removeprefix("app-")
    if kind == "service":
        name = name.partition("@")[0]
    elif "-" in name:
        name = name.rpartition("-")[0]
    parts = name.split("-", 1)
    found = [name] + parts[1:]
    return [re.sub(r"\\x([0-9a-f]{2})", lambda code: chr(int(code[1], 16)), one)
            for one in found if one]


class Manager:
    """The user's systemd manager, through systemctl."""

    def __init__(self, run=subprocess.run):
        self._run = run

    def _systemctl(self, *arguments):
        try:
            done = self._run(["systemctl", "--user", *arguments], capture_output=True,
                             text=True, timeout=10, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return done.stdout if done.returncode == 0 else None

    def units(self):
        """{unit: {"cgroup": path, "frozen": bool}} of what runs."""
        text = self._systemctl("show", "--property=Id,ControlGroup,FreezerState,CanFreeze,"
                               "ActiveState", "app-*") or ""
        found = {}
        for block in text.split("\n\n"):
            values = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
            if values.get("ActiveState") == "active" and values.get("CanFreeze") == "yes" \
                    and values.get("ControlGroup"):
                found[values["Id"]] = {"cgroup": values["ControlGroup"],
                                       "frozen": values.get("FreezerState") in ("frozen", "freezing")}
        return found

    def freeze(self, unit):
        return self._systemctl("freeze", unit) is not None

    def thaw(self, unit):
        return self._systemctl("thaw", unit) is not None


# -- what an application is doing ------------------------------------------------

def processes(cgroup, root=CGROUPS):
    found = []
    for directory, _names, _files in os.walk(root / cgroup.lstrip("/")):
        try:
            found += Path(directory, "cgroup.procs").read_text().split()
        except OSError:
            pass
    return found


def _number(pattern, text):
    match = re.search(pattern, text)
    return int(match[1]) if match else 0


class Sample:
    """What an application has used up to now."""

    def __init__(self, cgroup, sockets, root=CGROUPS, proc=Path("/proc"), clock=time.monotonic):
        self.time = clock()
        self.game = False
        self.written = {}
        try:
            text = (root / cgroup.lstrip("/") / "cpu.stat").read_text()
        except OSError:
            text = ""
        self.cpu = _number(r"usage_usec (\d+)", text) / 1e6
        self.pids = set(processes(cgroup, root))
        for pid in self.pids:
            try:
                self.written[pid] = _number(r"(?m)^write_bytes: (\d+)",
                                            (proc / pid / "io").read_text())
            except OSError:
                pass
            try:
                # The process Steam starts each game under.
                self.game |= b"SteamLaunch" in (proc / pid / "cmdline").read_bytes().split(b"\0")
            except OSError:
                pass
        # Not a sum: a connection that has ended must not count as less.
        self.network = {name: count for name, (pids, count) in sockets.items()
                        if pids & self.pids}

    @staticmethod
    def _grown(before, after):
        return sum(max(0, count - before.get(name, 0)) for name, count in after.items())

    def busy(self, before):
        """Why it must not be frozen, or an empty string."""
        seconds = max(0.001, self.time - before.time)
        if self.game or before.game:
            return "a game runs"
        if self._grown(before.network, self.network) / seconds > BUSY_NETWORK:
            return "network"
        if self._grown(before.written, self.written) / seconds > BUSY_WRITTEN:
            return "writes files"
        if (self.cpu - before.cpu) / seconds > BUSY_CPU:
            return "processor"
        return ""


def parse_sockets(text):
    """{connection: (process numbers, bytes both ways)} from ss -tinpHO."""
    found = {}
    for line in text.splitlines():
        pids = set(re.findall(r"pid=(\d+)", line))
        fields = line.split()
        if pids and len(fields) > 4:
            found[" ".join(fields[3:5])] = (pids, _number(r"bytes_received:(\d+)", line)
                                            + _number(r"bytes_sent:(\d+)", line))
    return found


def read_sockets(run=subprocess.run):
    try:
        done = run(["ss", "-tinpHO"], capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_sockets(done.stdout)


def playing(run=subprocess.run):
    """The process numbers that play or record sound now, or None when some
    sound cannot be told apart: then nothing is frozen."""
    pids = set()
    for kind in ("sink-inputs", "source-outputs"):
        try:
            done = run(["pactl", "-f", "json", "list", kind], capture_output=True, text=True,
                       timeout=5, check=False)
            streams = json.loads(done.stdout or "[]")
        except (OSError, subprocess.TimeoutExpired, ValueError):
            return None
        for stream in streams:
            if stream.get("corked"):
                continue
            known = stream.get("properties", {})
            # The speakers' own filter: what plays into it has a stream too.
            if known.get("node.virtual") == "true":
                continue
            # Inside a sandbox a process knows itself by another number.
            pid = known.get("pipewire.sec.pid") or known.get("application.process.id")
            if not pid:
                return None
            pids |= {str(pid), str(known.get("application.process.id", pid))}
    return pids


# -- the service -----------------------------------------------------------------

def screens_dark(root=PANELS):
    """Whether every connected screen is off, a monitor at the USB port
    included.  What is not a screen (Writeback) is never "connected"."""
    states = []
    for connector in Path(root).glob("card*-*"):
        try:
            if (connector / "status").read_text().strip() == "connected":
                states.append((connector / "dpms").read_text().strip())
        except OSError:
            return False
    return bool(states) and all(state == "Off" for state in states)


class Freezer:
    def __init__(self, dark=screens_dark, manager=None, choice=load, sockets=read_sockets, sound=playing,
                 sample=Sample, sleep=time.sleep, clock=time.monotonic, log=print,
                 note=remember):
        self.dark, self._choice = dark, choice
        self._manager = manager if manager is not None else Manager()
        self._sockets, self._sound, self._sample = sockets, sound, sample
        self._sleep, self._clock, self._log = sleep, clock, log
        self.frozen = set()
        self._dark_since = None
        self._next_look = 0
        self._note, self._next_note = note, 0

    def thaw_all(self):
        for unit in sorted(self.frozen):
            if self._manager.thaw(unit):
                self._log(f"thawed {unit}")
        self.frozen.clear()

    def recover(self):
        """Something a service before this one left frozen."""
        self.frozen = {unit for unit, state in self._manager.units().items() if state["frozen"]}
        self.thaw_all()

    def _watch(self, seconds):
        """Waits; False as soon as the screen is on."""
        end = self._clock() + seconds
        while self._clock() < end:
            self._sleep(min(DARK_POLL_SECONDS, max(0.01, end - self._clock())))
            if not self.dark():
                return False
        return True

    def _wanted(self):
        choice = self._choice()
        if not choice["enabled"]:
            return {}
        apps = set(choice["apps"])
        return {unit: state["cgroup"] for unit, state in self._manager.units().items()
                if not state["frozen"] and apps & set(app_ids(unit))}

    def look(self):
        """Freezes the chosen applications that do nothing."""
        units = self._wanted()
        if not units:
            return
        sockets = self._sockets()
        before = {unit: self._sample(cgroup, sockets) for unit, cgroup in units.items()}
        if not self._watch(SAMPLE_SECONDS):
            return
        sockets, sound = self._sockets(), self._sound()
        for unit, cgroup in units.items():
            after = self._sample(cgroup, sockets)
            if sound is None or sound & after.pids:
                reason = "sound"
            else:
                reason = after.busy(before[unit])
            if reason:
                self._log(f"left alone {unit}: {reason}")
                continue
            if not self.dark():
                return
            # Remembered first: if this service ends in between, it is thawed.
            self.frozen.add(unit)
            if self._manager.freeze(unit):
                self._log(f"frozen {unit}")
            else:
                self._manager.thaw(unit)
                self.frozen.discard(unit)

    def step(self):
        """One look at the screen, and the time until the next."""
        now = self._clock()
        if not self.dark():
            self._dark_since = None
            self.thaw_all()
            if now >= self._next_note:
                self._note(self._manager.units())
                self._next_note = now + SEEN_SECONDS
            return LIT_POLL_SECONDS
        if self._dark_since is None:
            self._dark_since, self._next_look = now, now + GRACE_SECONDS
        if now >= self._next_look:
            self.look()
            self._next_look = self._clock() + AGAIN_SECONDS
            if not self.dark():
                return 0
        return DARK_POLL_SECONDS if self.frozen else LIT_POLL_SECONDS

    def run(self):
        self.recover()
        try:
            while True:
                self._sleep(self.step())
        finally:
            self.thaw_all()
