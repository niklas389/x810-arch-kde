# SPDX-License-Identifier: MIT
"""Battery: live level and readings, the charge limit, fast charging and what
stays on in sleep (upstream's battery_page.py and ChargeLimitGroup).

Changes run upstream's galaxy-companion-charge-limit helper through pkexec.
Upstream's window prefers its session service's Battery1 interface when that
runs, but the service only runs the same helper and reads the same state
files, which this bridge reads again on every refresh.
"""
from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface

from galaxy_companion import battery_info
from galaxy_companion import charge_limit
from galaxy_companion import double_tap
from galaxy_companion import fast_charge
from galaxy_companion import wifi_sleep

from . import last_sleep
from .background import BackgroundRead
from .helper import run_privileged
from .i18n import _
from .polling import PolledBridge

REFRESH_MS = 2000
CHARGE_HELPER = "/usr/libexec/galaxy-companion-charge-limit"
UPOWER = ("org.freedesktop.UPower", "/org/freedesktop/UPower/devices/DisplayDevice",
          "org.freedesktop.UPower.Device")
UPOWER_TIMEOUT_MS = 2000


def _volts(value):
    return f"{value:.2f} V"


def _amps(value):
    return f"{value * 1000:+.0f} mA" if abs(value) < 1 else f"{value:+.2f} A"


def _watts(value):
    return f"{value:+.1f} W"


def upower_times():
    """(seconds until full, seconds until empty) as UPower averages them;
    None for one it does not report."""
    upower = QDBusInterface(*UPOWER, QDBusConnection.systemBus())
    upower.setTimeout(UPOWER_TIMEOUT_MS)
    return upower.property("TimeToFull"), upower.property("TimeToEmpty")


def read_snapshot():
    """Everything a refresh shows.  Runs off the GUI thread."""
    time_to_full, time_to_empty = upower_times()
    fast = fast_charge.available()
    return {
        "info": battery_info.read(),
        "time_to_full": time_to_full,
        "time_to_empty": time_to_empty,
        "fast_present": fast and fast_charge.present(),
        "fast_running": fast_charge.running() if fast else None,
        "sleep": last_sleep.read(),
    }


def status_text(snapshot):
    info = snapshot["info"]
    level, status = info["level"], info["status"]
    if status == "Charging":
        text = _("Fast charging") if snapshot["fast_running"] else _("Charging")
        left = battery_info.format_duration(snapshot["time_to_full"])
        if left:
            text = _("{state} · {time} until full").format(state=text, time=left)
        return text
    if status == "Discharging":
        left = battery_info.format_duration(snapshot["time_to_empty"])
        if left:
            return _("On battery · about {time} left").format(time=left)
        return _("On battery")
    if status == "Full":
        return _("Fully charged")
    if status == "Not charging":
        end = info["limit_end"]
        if end is not None and end < 100 and level is not None and level >= end - 1:
            return _("Plugged in · holding at the {percent} % limit").format(percent=end)
        return _("Plugged in, not charging")
    return status or ""


def charger_text(info):
    if not info["plugged"]:
        return _("Not plugged in")
    parts = [battery_info.adapter_name(info) or _("Connected")]
    watts = battery_info.adapter_power(info)
    if watts:
        parts.append(f"{info['adapter_voltage']:.1f} V · {info['adapter_current']:.2f} A "
                     f"({watts:.0f} W)")
    return " · ".join(parts)


def _health(info):
    percent = battery_info.health_percent(info)
    if percent is not None:
        return f"{percent} %"
    health = info["health"]
    return health if health not in (None, "Unknown") else None


def _design_voltage(info):
    low, high = info["design_voltage_min"], info["design_voltage_max"]
    if low and high:
        return f"{low:.2f}–{high:.2f} V"
    if high:
        return _("up to {volts}").format(volts=_volts(high))
    return None


def _thresholds(info):
    start, end = info["limit_start"], info["limit_end"]
    if end is None:
        return None
    if end >= 100:
        return _("No limit")
    if start is not None:
        return _("Stops at {end} %, resumes below {start} %").format(end=end, start=start)
    return _("Stops at {end} %").format(end=end)


def _technology(info):
    technology = info["technology"]
    if technology in (None, "Unknown"):
        return None
    return {"Li-ion": _("Lithium-ion"), "Li-poly": _("Lithium polymer")}.get(
        technology, technology)


def detail_rows(info):
    """The Details group: a reading the driver does not give has no row."""
    def shown(key, form):
        return form(info[key]) if info[key] is not None else None

    values = (
        (_("Voltage"), shown("voltage", _volts)),
        (_("Average voltage"), shown("voltage_avg", _volts)),
        (_("Open-circuit voltage"), shown("voltage_ocv", _volts)),
        (_("Current"), shown("current", _amps)),
        (_("Average current"), shown("current_avg", _amps)),
        (_("Temperature"), shown("temperature", lambda value: f"{value:.1f} °C")),
        (_("Health"), _health(info)),
        (_("Charge cycles"), shown("cycles", str)),
        (_("Design capacity"),
         info["design_capacity"] and f"{info['design_capacity']:,.0f} mAh"),
        (_("Full charge capacity"),
         info["full_capacity"] and f"{info['full_capacity']:,.0f} mAh"),
        (_("Design voltage"), _design_voltage(info)),
        (_("Charge thresholds"), _thresholds(info)),
        (_("Technology"), _technology(info)),
    )
    return [{"title": title, "value": value} for title, value in values if value]


# Shown until the first snapshot arrives.
NO_READINGS = {
    "level": 0, "levelText": "", "levelNote": "", "status": "", "charger": "", "power": "",
    "fastChargePresent": False, "fastChargeState": "", "details": [],
    "lastSleep": last_sleep.view(None),
}


def readings(snapshot):
    """One snapshot as the page shows it."""
    info = snapshot["info"]
    level = info["level"]
    if not snapshot["fast_present"]:
        fast_state = _("Unavailable")
    else:
        fast_state = _("In use") if snapshot["fast_running"] else ""
    return {
        "level": level or 0,
        "levelText": f"{level} %" if level is not None else _("Unknown"),
        "levelNote": (_("The battery is at {percent} %").format(percent=level)
                      if level is not None else ""),
        "status": status_text(snapshot),
        "charger": charger_text(info),
        "power": _watts(info["power"]) if info["power"] is not None else "",
        "fastChargePresent": bool(snapshot["fast_present"]),
        "fastChargeState": fast_state,
        "details": detail_rows(info),
        "lastSleep": last_sleep.view(snapshot["sleep"]),
    }


def read_settings(levels):
    """The saved choices, from upstream's state files."""
    limit = charge_limit.load() if charge_limit.available() else None
    return {
        "limitEnabled": bool(limit and limit["enabled"]),
        "limitIndex": levels.index(limit["limit"]) if limit and limit["limit"] in levels else 0,
        "fastCharge": fast_charge.available() and fast_charge.enabled(),
        "doubleTap": double_tap.available() and double_tap.enabled(),
        "wifiSleep": wifi_sleep.available() and wifi_sleep.enabled(),
    }


class BatteryBridge(PolledBridge):
    readingsChanged = Signal()
    settingsChanged = Signal()
    # A helper refused or failed: what to tell the user.
    changeFailed = Signal(str)
    readFailed = Signal(str)

    def __init__(self, parent=None, privileged=run_privileged):
        super().__init__(REFRESH_MS, parent)
        self._privileged = privileged
        self._levels = charge_limit.levels()
        self._features = {
            "chargeLimit": charge_limit.available(),
            "fastCharge": fast_charge.available(),
            "fastChargeDescription": _(
                "Charge faster with an adapter that supports it ({adapter}). "
                "When off, every adapter charges at normal speed, which is "
                "gentler on the battery."
            ).format(adapter=fast_charge.config().get("adapter", "USB PD PPS")),
            "doubleTap": double_tap.available(),
            "wifiSleep": wifi_sleep.available(),
            "levels": [f"{level} %" for level in self._levels],
        }
        self._readings = NO_READINGS
        self._settings = read_settings(self._levels)
        # Helper runs under way; the saved choices are not read back meanwhile,
        # or the switch would jump to the old state until the helper is done.
        self._changing = 0
        self._reader = BackgroundRead(read_snapshot, self)
        self._reader.finished.connect(self._show)
        self._reader.failed.connect(self.readFailed)

    @Property("QVariantMap", constant=True)
    def features(self):
        return self._features

    @Property("QVariantMap", notify=readingsChanged)
    def readings(self):
        return self._readings

    @Property("QVariantMap", notify=settingsChanged)
    def settings(self):
        return self._settings

    def refresh(self):
        self._reader.start()
        if not self._changing:
            self._read_settings()

    def _show(self, snapshot):
        self._readings = readings(snapshot)
        self.readingsChanged.emit()

    def _read_settings(self):
        self._settings = read_settings(self._levels)
        self.settingsChanged.emit()

    def _change(self, wanted, arguments, failed_message):
        """Shows the wanted state, runs the helper, then shows what is really
        in effect: after a refusal that is the old state again."""
        self._settings = {**self._settings, **wanted}
        self.settingsChanged.emit()
        self._changing += 1

        def done(reason):
            self._changing -= 1
            if reason is not None:
                self.changeFailed.emit(f"{failed_message}: {reason}")
            if not self._changing:
                self._read_settings()
            self._reader.start()

        self._privileged(self, [CHARGE_HELPER, *arguments], done)

    @Slot(bool, int)
    def setChargeLimit(self, enabled, index):
        self._change({"limitEnabled": enabled, "limitIndex": index},
                     ["set", "on" if enabled else "off", str(self._levels[index])],
                     _("Couldn't change the charge limit"))

    @Slot(bool)
    def setFastCharge(self, enabled):
        self._change({"fastCharge": enabled}, ["fast-charge", "on" if enabled else "off"],
                     _("Couldn't change it"))

    @Slot(bool)
    def setDoubleTap(self, enabled):
        self._change({"doubleTap": enabled}, ["double-tap", "on" if enabled else "off"],
                     _("Couldn't change it"))

    @Slot(bool)
    def setWifiSleep(self, enabled):
        self._change({"wifiSleep": enabled}, ["wifi-sleep", "on" if enabled else "off"],
                     _("Couldn't change it"))
