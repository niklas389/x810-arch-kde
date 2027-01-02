# SPDX-License-Identifier: MIT
"""A Galaxy Tab S9+ made of files: what upstream's modules read on the tablet,
in a temporary directory, and stand-ins for the privileged helpers, the
session service, the boot helpers, the encryption's helper and fprintd's client."""
from contextlib import ExitStack
import copy
from dataclasses import replace
from functools import partial
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import mock

from gi.repository import Gio
from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

import galaxy_companion_kde  # first: it puts upstream's package on the path
from galaxy_companion import adb, battery_info, boot_core, boot_sets, charge_limit, double_tap, equalizer
from galaxy_companion import fast_charge, flashlight, sensors, sleep_mode, speaker_protection
from galaxy_companion import spen_info, touch_sensitivity, usb_data, wifi_sleep
from galaxy_companion.fingerprint_state import FingerprintState
from galaxy_companion.hardware import HardwareState

from galaxy_companion_kde import background_apps_bridge, battery_bridge, boot_check, last_sleep
from galaxy_companion_kde import dualboot_bridge, encryption_bridge
from galaxy_companion_kde import fingerprint_bridge, gps_bridge
from galaxy_companion_kde.settings_bridge import SCHEMA

BATTERY = {
    "capacity": "76", "status": "Charging", "technology": "Li-ion", "health": "Good",
    "voltage_now": "4212000", "voltage_avg": "4200000", "current_now": "2500000",
    "current_avg": "2400000", "temp": "312", "charge_full_design": "10090000",
    "charge_full": "9585000", "voltage_max_design": "4470000", "cycle_count": "41",
    "charge_control_end_threshold": "100",
}
CHARGER = {"online": "1", "usb_type": "Unknown SDP [PD_PPS]",
           "voltage_max": "9000000", "current_max": "5000000"}
LIVE_SPEAKERS = {amp: {"set_status": 2, "r_selected": 5000 + index}
                 for index, amp in enumerate(speaker_protection.AMPS)}
# What galaxy-companion-boot-status prints with both systems saved.
BOOT_STATUS = {
    "current": "arch", "running": "arch", "noask": False,
    "sets": [
        {"id": "android", "label": "One UI", "kind": "android", "complete": True},
        {"id": "arch", "label": "Arch Linux", "kind": "linux", "complete": True},
    ],
    "storage": {"linux": {"total": 128_000_000_000, "used": 40_000_000_000, "known": True},
                "android": {"total": 384_000_000_000}},
}
SILO = {"docked": "1", "orientation": "upside", "charging": "charging",
        "driver": "samsung-wacom-w90xx"}
DIGITIZER = {"present": True, "module_version": 0x2d, "pressure_levels": 4096, "tilt": 63,
             "grid": (26312, 16440)}
USER = adb.current_user()


def application():
    """The one QApplication of the test run."""
    if QApplication.instance() is None:
        QApplication(sys.argv[:1])
        # The offscreen platform has no icon theme of its own; upstream's
        # device icons are in its package, beside its library.
        QIcon.setThemeSearchPaths(["/usr/share/icons", str(
            Path(galaxy_companion_kde.UPSTREAM_LIB).parent.parent / "share/icons")])
        QIcon.setThemeName("breeze")
        QQuickStyle.setStyle("org.kde.desktop")
    return QApplication.instance()


def wait_for(signal, timeout_ms=5000):
    """Runs the event loop until `signal` fires; False when it did not."""
    loop = QEventLoop()
    fired = []

    def on_signal(*_args):
        fired.append(True)
        loop.quit()

    signal.connect(on_signal)
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    signal.disconnect(on_signal)
    return bool(fired)


def pause(milliseconds):
    """Runs the event loop for a while: timers, animations, queued signals."""
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


def wait_until(condition, timeout_ms=5000):
    """Runs the event loop until condition() holds; False when it never did."""
    for _attempt in range(timeout_ms // 50):
        if condition():
            return True
        pause(50)
    return bool(condition())


def settle():
    """Delivers what is already queued for the GUI thread."""
    QCoreApplication.processEvents()


def memory_settings(directory):
    """Galaxy Companion's settings from upstream's schema, kept in memory."""
    schemas = Path(galaxy_companion_kde.UPSTREAM_LIB).parent.parent / "share/glib-2.0/schemas"
    subprocess.run(["glib-compile-schemas", f"--targetdir={directory}", str(schemas)],
                   check=True)
    source = Gio.SettingsSchemaSource.new_from_directory(
        str(directory), Gio.SettingsSchemaSource.get_default(), False)
    return Gio.Settings.new_full(source.lookup(SCHEMA, False),
                                 Gio.memory_settings_backend_new(), None)


class FakeProxy:
    def __init__(self):
        self.owner = ":1.42"
        self.callbacks = []

    def get_name_owner(self):
        return self.owner

    def connect(self, _signal, callback):
        self.callbacks.append(callback)


class FakeHardwareClient:
    """galaxy_companion.hardware.HardwareClient with the service played by
    the test: change() is what a property change of the service does."""

    def __init__(self):
        self.state = HardwareState()
        self.proxy = None
        self.callbacks = []

    def connect(self, _signal, callback):
        self.callbacks.append(callback)

    def change(self, **values):
        if self.proxy is None:
            self.proxy = FakeProxy()
        self.state = replace(self.state, **values)
        for callback in self.callbacks:
            callback(self)

    def stop(self):
        self.proxy.owner = None
        for callback in self.proxy.callbacks:
            callback(self.proxy, None)


class FakeBoot:
    """galaxy_companion.boot_sets with the helpers played by the test."""

    describe = staticmethod(boot_sets.describe)

    def __init__(self):
        self.status = copy.deepcopy(BOOT_STATUS)
        self.calls = []
        # What galaxy-companion-boot-switch prints, and how it ends.
        self.switch_events = [{"kind": "progress", "code": "writing", "part": "boot"},
                              {"kind": "progress", "code": "written"}]
        self.switch_ok = True
        self.noask_refused = False
        self.reboot_result = (True, "")

    @staticmethod
    def noask_available():
        return True

    @staticmethod
    def reboot_modes():
        return ["recovery", "download"]

    def read_status(self, on_done):
        self.calls.append(("status",))
        QTimer.singleShot(0, lambda: on_done(copy.deepcopy(self.status)))

    def switch(self, set_id, reboot, on_progress, on_done):
        self.calls.append(("switch", set_id, reboot))

        def run():
            for event in self.switch_events:
                on_progress(event)
            if self.switch_ok:
                self.status["current"] = set_id
            on_done(self.switch_ok)

        QTimer.singleShot(0, run)

    def set_noask(self, enabled, on_done):
        self.calls.append(("noask", enabled))
        if not self.noask_refused:
            self.status["noask"] = enabled
        QTimer.singleShot(0, lambda: on_done(self.status["noask"]))

    def reboot_into(self, mode, on_done):
        self.calls.append(("reboot", mode))
        QTimer.singleShot(0, lambda: on_done(*self.reboot_result))


class FakeFingerprintManager:
    """galaxy_companion.fingerprint.FingerprintManager with fprintd's client
    played by the test: event() is a line of the client, finish() its end."""

    def __init__(self, updated, finished):
        self.updated, self.finished = updated, finished
        self.running = False
        self.log_path = None
        self.started = []
        self.stopped = 0
        self.state = None

    def start(self, mode, finger=None):
        self.started.append((mode, finger))
        self.state = FingerprintState(mode, finger)
        self.running = True
        self.log_path = None if mode == "list" else "/fake/fingerprint-tests/run.jsonl"
        self.updated(dict(self.state.data))
        return True

    def stop(self):
        self.stopped += 1
        self.state.data["status"] = "stopping"
        self.updated(dict(self.state.data))

    def event(self, **event):
        self.state.event(event)
        self.updated(dict(self.state.data))

    def finish(self, status, error=None):
        self.running = False
        self.state.data.update(status=status, error=error)
        self.updated(dict(self.state.data))
        self.finished(dict(self.state.data))


class FakeEncryption:
    """gts9p-encryption behind its helper, played by the test: `values` is what
    its "state" says, for a tablet that is encrypted and has everything."""

    PLAIN = {"encrypted": "no", "opened": "none", "sector_size": "", "key_slots": "0",
             "recovery_key": "no", "boot_pin": "no", "header_copy": "none"}

    def __init__(self, **values):
        self.values = {
            "format": "1", "partition": "linuxroot",
            "device": "/dev/disk/by-partlabel/linuxroot", "encrypted": "yes", "encrypting": "no",
            "opened": "engine", "sector_size": "512", "key_slots": "2", "recovery_key": "yes",
            "boot_pin": "yes", "header_copy": "current", "request_encrypt": "no",
            "request_pin": "no", "encrypt_failed": "", "pin_result": "", "switch_off": "never"}
        self.values.update(values)
        # What boot_check.read() gives: None, {} or the results.
        self.check = None
        self.reads = 0
        # Every request: the program, its word and what it could read.
        self.requests = []
        # Set to a reason to refuse: the next readings, the next requests.
        self.unreadable = None
        self.refusal = None
        self.restarts = 0
        self.restart_failure = None

    def text(self):
        return "".join(f"{key}={value}\n" for key, value in self.values.items())

    def read(self):
        self.reads += 1
        if self.unreadable is not None:
            return {"error": self.unreadable}
        return encryption_bridge.parse(self.text())

    def found(self, **results):
        """The check of this start is done: everything as it should be, but
        for `results`."""
        self.check = {"start": "", "result": "ok", "encrypted": self.values["encrypted"],
                      **dict.fromkeys(("boot", "init_boot", "vendor_boot", "dtbo", "vbmeta",
                                       "recovery", "header"), "ok"), **results}

    def read_check(self):
        return self.check

    def privileged(self, _parent, argv, done, typed=None):
        self.requests.append((*argv, typed))
        if self.refusal is None:
            if argv[1] == "request-pin":
                self.values.update(request_pin="yes", pin_result="")
            elif argv[1] == "request-encrypt":
                self.values["request_encrypt"] = "yes"
            elif argv[1] == "accept-changes":
                self.found()
            elif argv[1].startswith("switch-off-"):
                self.values["switch_off"] = argv[1].removeprefix("switch-off-")
            else:
                self.values.update(request_pin="no", request_encrypt="no")
        QTimer.singleShot(0, partial(done, self.refusal))

    def restart(self, done):
        self.restarts += 1
        done(self.restart_failure)


class FakeLight:
    """galaxy_companion.sensors.LightLevel without iio-sensor-proxy."""

    def __init__(self):
        self.claimed = False

    def claim(self):
        self.claimed = True

    def release(self):
        self.claimed = False

    def available(self):
        return True

    def orientation(self):
        return "left-up"


# org.dmail.Location1's list: system, number, band, carrier, dB-Hz, elevation,
# azimuth, tracked, used, ephemeris, almanac.
GPS_SKY = [
    ("galileo", 3, "E1", 1575.42e6, 31.0, 20.0, 300.0, True, False, True, True),
    ("gps", 14, "L1 C/A", 1575.42e6, 44.0, 62.0, 45.0, True, True, True, True),
    ("gps", 14, "L5", 1176.45e6, 41.0, 62.0, 45.0, True, True, True, True),
    ("gps", 7, "L1 C/A", 1575.42e6, 38.0, 35.0, 190.0, True, True, True, True),
    ("glonass", 92, "G1", 1602.0e6, float("nan"), float("nan"), float("nan"), False, False,
     False, True),
]


class FakeAssist:
    """gps_assist.GpsAssist without the helper's files."""

    helper = "/usr/libexec/gts9p-gnss-assist"

    def __init__(self, saved="grapheneos", present=True):
        self.saved, self.present = saved, present

    def available(self):
        return self.present

    def choice(self):
        return self.saved

    def updated(self):
        return "Not yet"


class FakeReceiver:
    """gps_bridge.Receiver without the bus; `changed` and `failed` play the service."""

    def __init__(self):
        self.calls = []
        self.changed = self.failed = None

    def start(self, changed, failed):
        self.calls.append("start")
        self.changed, self.failed = changed, failed

    def stop(self):
        self.calls.append("stop")


def sensor_stream(sensor, callback):
    """Upstream's stream reading a stand-in for ssccli: three measurements."""
    lines = {
        "compass": "Compass sensor measurement: 90.0",
        "light": "Light sensor measurement: 312.000000 Lux",
        "accelerometer": "Accelerometer sensor measurement: X=0.10 Y=-0.20 Z=9.81",
        "gyroscope": "Gyroscope sensor measurement: X=0.10 Y=0.00 Z=-0.20",
        "magnetometer": "Magnetometer sensor measurement: X=20.0 Y=-30.0 Z=40.0",
    }[sensor]
    script = f"for i in 1 2 3; do echo '{lines}'; done; sleep 30"
    return sensors.SensorStream(sensor, callback, command=["sh", "-c", script])


class FakeTablet:
    """Use as a context manager; `root` holds the files, to change them."""

    def __init__(self):
        self._stack = ExitStack()
        self.root = Path(self._stack.enter_context(tempfile.TemporaryDirectory()))
        # Every privileged run asked for: the helper without its
        # "galaxy-companion-" and its arguments.
        self.helper_runs = []
        # Set to a reason to make the helper refuse the next runs.
        self.helper_failure = None
        self.upower = (3720, 0)
        self.adbd_active = True
        self.settings = memory_settings(self.root)

    def write(self, directory, values):
        directory = self.root / directory
        directory.mkdir(parents=True, exist_ok=True)
        for name, value in values.items():
            (directory / name).write_text(value + "\n")

    def __enter__(self):
        root = self.root
        self.write("power_supply/sm5714-battery", BATTERY)
        self.write("power_supply/sm5714-usb", CHARGER)
        # Eight hours, 1.0 % of the battery: 980 tenths of raw percent are full.
        self.write("gauge", {"last_sleep": "28800000 20090 19839 -9 -9", "capacity_max": "980"})
        self.write("parameters", {"fast_charge": "Y", "active": "Y", "double_tap_wake": "N",
                                  "high_sensitivity": "N"})
        self.write("speakers", {"status.json": json.dumps({"state": "active", "detail": ""})})
        (root / "state").mkdir()
        self.limit_state = root / "state/charge-limit.json"
        self.fast_state = root / "state/fast-charge.json"
        self.tap_state = root / "state/double-tap.json"
        self.touch_state = root / "state/touch-sensitivity.json"
        self.wifi_flag = root / "state/keep-in-sleep"
        self.adb_keys = root / "adbd" / USER / "adb_keys"
        self.adb_keys.parent.mkdir(parents=True)
        self.adb_keys.write_text("key-one laptop\nkey-two desktop\n")
        (root / "adbd/settings").mkdir()
        self.deep_flag = root / "state/allow-deep-sleep"
        self.usb_data_flag = root / "state/usb-data-disabled"
        self.write("power", {"mem_sleep": "[s2idle] deep"})
        self.write("leds/white:flash", {"brightness": "0", "max_brightness": "255"})
        self.reset_helper = root / "galaxy-companion-factory-reset"
        self.reset_helper.touch()
        self.reset_setup = root / "gnome-initial-setup"
        self.reset_setup.touch()
        self.encryption_command = root / "gts9p-encryption"
        self.encryption_command.touch()
        self.finger_names = root / "config/fingerprint-names.json"
        self.freeze_service = root / "gts9p-app-freeze"
        self.freeze_service.touch(mode=0o755)
        patches = (
            (battery_info, "read", partial(battery_info.read, root=root / "power_supply")),
            (charge_limit, "load", partial(charge_limit.load, path=self.limit_state)),
            (fast_charge, "parameter", lambda: root / "parameters/fast_charge"),
            (fast_charge, "load", partial(fast_charge.load, path=self.fast_state)),
            (double_tap, "parameter", lambda: root / "parameters/double_tap_wake"),
            (double_tap, "load", partial(double_tap.load, path=self.tap_state)),
            (touch_sensitivity, "parameter", lambda: root / "parameters/high_sensitivity"),
            (touch_sensitivity, "load", partial(touch_sensitivity.load, path=self.touch_state)),
            (wifi_sleep, "available", lambda: True),
            (wifi_sleep, "enabled", partial(wifi_sleep.enabled, flag=self.wifi_flag)),
            (equalizer, "available", lambda: True),
            (speaker_protection, "available", lambda: True),
            (speaker_protection, "read_status",
             partial(speaker_protection.read_status, path=root / "speakers/status.json")),
            (speaker_protection, "read_live", lambda: LIVE_SPEAKERS),
            (battery_bridge, "upower_times", lambda: self.upower),
            (last_sleep, "read", partial(last_sleep.read, gauge=root / "gauge")),
            # What the port installs, whatever the machine running the tests has.
            (boot_sets, "available", lambda: True),
            (boot_core, "set_ids", lambda: ["android", "ubuntu"]),
            (boot_core, "kind_of", lambda name: "android" if name == "android" else "linux"),
            (sensors, "available", lambda: True),
            (gps_bridge, "available", lambda: True),
            (adb, "available", lambda: True),
            (adb, "usb_supported", lambda: True),
            (adb, "read_settings", partial(adb.read_settings, base=root / "adbd/settings")),
            (adb, "keys_path", partial(adb.keys_path, base=root / "adbd")),
            (adb, "active", lambda _user: self.adbd_active),
            (adb, "wireless_addresses", lambda: ["192.168.1.20"]),
            (sleep_mode, "available", lambda: True),
            (sleep_mode, "deep_allowed", partial(sleep_mode.deep_allowed, path=self.deep_flag)),
            (sleep_mode, "in_use", partial(sleep_mode.in_use, path=root / "power/mem_sleep")),
            (usb_data, "available", lambda: True),
            (usb_data, "enabled", partial(usb_data.enabled, flag=self.usb_data_flag)),
            (flashlight, "LEDS", root / "leds"),
            # Not the settings of whoever runs the tests.
            (flashlight, "_settings", lambda: []),
            (spen_info, "silo", lambda: dict(SILO)),
            (spen_info, "info", lambda: dict(DIGITIZER)),
            (dualboot_bridge, "FACTORY_RESET_HELPER", str(self.reset_helper)),
            (dualboot_bridge, "FACTORY_RESET_SETUP", str(self.reset_setup)),
            # Never the machine's own command and helpers.
            (encryption_bridge, "COMMAND", str(self.encryption_command)),
            (encryption_bridge, "STATE_HELPER", str(root / "companion-state")),
            (encryption_bridge, "REQUEST_HELPER", str(root / "companion")),
            (boot_check, "RESULT", str(root / "boot-check.result")),
            (background_apps_bridge, "SERVICE", str(self.freeze_service)),
            # Not the names whoever runs the tests gave their own fingers.
            (fingerprint_bridge, "names_file", lambda: self.finger_names),
        )
        for module, name, replacement in patches:
            self._stack.enter_context(mock.patch.object(module, name, replacement))
        self._stack.enter_context(mock.patch.dict(
            "os.environ", {"XDG_CONFIG_HOME": str(root / "config"),
                           "XDG_STATE_HOME": str(root / "local-state")}))
        return self

    def __exit__(self, *exc):
        return self._stack.__exit__(*exc)

    @property
    def equalizer_file(self):
        return self.root / "config/gts9p-audio/equalizer.json"

    @property
    def led_brightness(self):
        return int((self.root / "leds/white:flash/brightness").read_text())

    def privileged(self, _parent, argv, done):
        """What upstream's helpers do to the state files, or a refusal;
        answers from the event loop, as the real run does."""
        helper = os.path.basename(argv[0]).removeprefix("galaxy-companion-")
        self.helper_runs.append([helper, *argv[1:]])
        if self.helper_failure is None:
            getattr(self, "_" + helper.replace("-", "_"))(*argv[1:])
        QTimer.singleShot(0, partial(done, self.helper_failure))

    def _gts9p_gnss_assist(self, *_arguments):
        """Saves nothing; a test changes its FakeAssist."""

    def _charge_limit(self, command, *arguments):
        if command == "set":
            charge_limit.save(arguments[0] == "on", int(arguments[1]), self.limit_state)
        elif command == "fast-charge":
            fast_charge.save(arguments[0] == "on", self.fast_state)
        elif command == "double-tap":
            double_tap.save(arguments[0] == "on", self.tap_state)
        elif command == "touch-sensitivity":
            touch_sensitivity.save(arguments[0] == "on", self.touch_state)
        else:
            self._flag(self.wifi_flag, arguments[0] == "on")

    def _adb(self, command, *arguments):
        if command == "set":
            (self.root / f"adbd/settings/{USER}.env").write_text(
                adb.format_settings(arguments[0] == "1", arguments[1] == "1"))

    def _sleep_mode(self, _command, mode):
        self._flag(self.deep_flag, mode == "deep")

    def _gts9p_still_rate(self, _command, _choice):
        """tests/test_display.py runs the real one."""

    def _usb_data(self, state):
        self._flag(self.usb_data_flag, state == "off")

    def _factory_reset(self, _command):
        """Schedules nothing here."""

    @staticmethod
    def _flag(path, present):
        if present:
            path.touch()
        else:
            path.unlink(missing_ok=True)
