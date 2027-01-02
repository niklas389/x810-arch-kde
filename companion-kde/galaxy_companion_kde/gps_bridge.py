# SPDX-License-Identifier: MIT
"""GPS: what the receiver sees, as gts9p-gnssd (package gts9p-device) gives it
on the system bus.  The receiver is in the modem and only works while somebody
holds Start, so this holds it only while the page is on screen.  The position
is shown and nothing else: not stored, not logged, not sent.  Where the
service's satellite data comes from is chosen here too (gps_assist.py)."""
import math
import os
import time

from gi.repository import Gio, GLib
from PySide6.QtCore import Property, QDateTime, QObject, QTimer, Signal, Slot

from .gps_assist import CHOICES, GpsAssist
from .helper import Refused, run_privileged
from .sensors_bridge import point

SERVICE = "/usr/libexec/gts9p-gnssd"
BUS_NAME, OBJECT_PATH = "org.dmail", "/org/dmail"
INTERFACE = "org.dmail.Location1"
PROPERTIES = "org.freedesktop.DBus.Properties"
TIMEOUT_MS = 10000
TICK_MS = 1000
NO_SIGNAL_S = 60  # searching this long without one satellite: say what helps
STRONGEST = 50.0  # dB-Hz, a full bar

# The service's names: what people call it, and the letter of the RINEX standard.
SYSTEMS = {"gps": ("GPS", "G"), "galileo": ("Galileo", "E"), "glonass": ("GLONASS", "R"),
           "beidou": ("BeiDou", "C"), "qzss": ("QZSS", "J"), "navic": ("NavIC", "I"),
           "sbas": ("SBAS", "S")}
ORDER = list(SYSTEMS)
EMPTY = {"State": "off", "SatellitesUsed": 0, "SatellitesTracked": 0, "Satellites": [],
         "Position": (math.nan,) * 6 + (0,), "Accuracies": (math.nan,) * 3}


def available():
    return os.path.exists(SERVICE)


class Receiver:
    """The service on the bus: start(changed, failed) and stop()."""

    def __init__(self, connect=lambda: Gio.bus_get_sync(Gio.BusType.SYSTEM, None)):
        self._connect = connect
        self._bus = None
        self._cancel = None
        self._watches = ()

    def start(self, changed, failed):
        try:
            self._bus = self._connect()
        except GLib.Error as error:
            failed(error.message)
            return
        self._cancel = cancel = Gio.Cancellable()

        def answered(bus, result, then=None):
            try:
                reply = bus.call_finish(result)
            except GLib.Error as error:
                if not cancel.is_cancelled():
                    failed(error.message)
            else:
                if then is not None and not cancel.is_cancelled():
                    then(reply.unpack()[0])

        def signalled(_bus, _sender, _path, _interface, _name, parameters):
            interface, values, _invalidated = parameters.unpack()
            if interface == INTERFACE and not cancel.is_cancelled():
                changed(values)

        def owner(_bus, _sender, _path, _interface, _name, parameters):
            _name, _old, new = parameters.unpack()
            if not new and not cancel.is_cancelled():
                failed("the GPS service stopped")

        flags = Gio.DBusSignalFlags.NONE
        self._watches = (
            self._bus.signal_subscribe(BUS_NAME, PROPERTIES, "PropertiesChanged", OBJECT_PATH,
                                       None, flags, signalled),
            self._bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus",
                                       "NameOwnerChanged", "/org/freedesktop/DBus", BUS_NAME,
                                       flags, owner))
        self._call(INTERFACE, "Start", None, answered)
        self._call(PROPERTIES, "GetAll", GLib.Variant("(s)", (INTERFACE,)),
                   lambda bus, result: answered(bus, result, changed))

    def _call(self, interface, method, parameters, done):
        self._bus.call(BUS_NAME, OBJECT_PATH, interface, method, parameters, None,
                       Gio.DBusCallFlags.NONE, TIMEOUT_MS, self._cancel, done)

    def stop(self):
        if self._cancel is None:
            return
        # The answers are of no interest any more; Start itself is already sent.
        self._cancel.cancel()
        self._cancel = None
        for watch in self._watches:
            self._bus.signal_unsubscribe(watch)
        self._watches = ()
        # NO_AUTO_START: a service that is gone holds nothing.
        self._bus.call(BUS_NAME, OBJECT_PATH, INTERFACE, "Stop", None, None,
                       Gio.DBusCallFlags.NO_AUTO_START, TIMEOUT_MS, None, None)


def known(value):
    return value is not None and math.isfinite(value)


def number(value, unit, digits=0):
    return f"{value:.{digits}f} {unit}" if known(value) else "—"


def coordinate(value, positive, negative):
    return f"{abs(value):.5f}° {positive if value >= 0 else negative}" if known(value) else "—"


def satellites(listed):
    """One entry for each satellite, which the service lists once per signal."""
    found = {}
    for system, ident, band, _frequency, strength, elevation, azimuth, tracked, used, *_ in listed:
        if system not in SYSTEMS:
            continue
        entry = found.setdefault((ORDER.index(system), ident), {
            "name": f"{SYSTEMS[system][0]} {ident}", "label": f"{SYSTEMS[system][1]}{ident}",
            "system": system, "bands": [], "strength": 0.0, "placed": False,
            "elevation": 0.0, "azimuth": 0.0, "tracked": False, "used": False})
        if band and tracked and band not in entry["bands"]:
            entry["bands"].append(band)
        if known(strength):
            entry["strength"] = max(entry["strength"], strength)
        if known(elevation) and known(azimuth) and elevation >= 0:
            entry.update(placed=True, elevation=elevation, azimuth=azimuth)
        entry["tracked"] |= tracked
        entry["used"] |= used
    result = []
    for _key, entry in sorted(found.items()):
        strength = entry["strength"] if entry["tracked"] else 0.0
        entry["level"] = min(strength / STRONGEST, 1.0)
        entry["signal"] = f"{strength:.0f} dB-Hz" if strength > 0 else "No signal"
        entry["details"] = ", ".join(entry.pop("bands"))
        result.append(entry)
    return result


def by_system(entries):
    """"GPS 9, Galileo 7": the satellites with a signal."""
    counts = {}
    for entry in entries:
        if entry["tracked"]:
            counts[entry["system"]] = counts.get(entry["system"], 0) + 1
    return ", ".join(f"{SYSTEMS[system][0]} {counts[system]}" for system in ORDER
                     if system in counts)


def readings(values, fixed):
    """The page's labels; a position only once this look at the page has one."""
    latitude, longitude, accuracy, altitude, speed, heading, utc_ms = (
        values["Position"] if fixed else EMPTY["Position"])
    vertical = values["Accuracies"][0] if fixed else math.nan
    return {
        "latitude": coordinate(latitude, "N", "S"),
        "longitude": coordinate(longitude, "E", "W"),
        "accuracy": f"± {accuracy:.0f} m" if known(accuracy) else "—",
        "altitude": number(altitude, "m") + (f" ± {vertical:.0f} m" if known(altitude)
                                             and known(vertical) else ""),
        "speed": number(speed * 3.6, "km/h", 1),
        "direction": f"{round(heading) % 360}° {point(heading)}" if known(heading) else "—",
        "time": (QDateTime.fromMSecsSinceEpoch(utc_ms).toString("HH:mm:ss") if utc_ms else "—"),
        "used": str(values["SatellitesUsed"]),
        "tracked": str(values["SatellitesTracked"]),
    }


class GpsBridge(QObject):
    activeChanged = Signal()
    changed = Signal()
    assistChanged = Signal()
    changeFailed = Signal(str)

    def __init__(self, parent=None, receiver=None, clock=time.monotonic, assist=None,
                 privileged=run_privileged):
        super().__init__(parent)
        self._receiver, self._clock = receiver or Receiver(), clock
        self._assist, self._privileged = assist or GpsAssist(), privileged
        self._assistance = {}
        self._show_assist()
        self._active = False
        self._tick = QTimer(self, interval=TICK_MS)
        self._tick.timeout.connect(self._show)
        self._clear()

    def _clear(self):
        self._values = dict(EMPTY)
        self._error = ""
        self._started = self._clock()
        self._searched = False  # seen without a position, so the first one can be timed
        self._first = None
        self._fixed = False
        self._render()

    def _set_active(self, active):
        if active == self._active:
            return
        self._active = active
        self._clear()
        if active:
            self._show_assist()
            self._tick.start()
            self._receiver.start(self._update, self._fail)
        else:
            self._tick.stop()
            self._receiver.stop()
        self.activeChanged.emit()
        self.changed.emit()

    def _fail(self, reason):
        self._values = dict(EMPTY)
        self._fixed, self._error = False, reason
        self._show()

    def _update(self, values):
        self._error = ""
        self._values.update({name: value for name, value in values.items() if name in EMPTY})
        state = self._values["State"]
        if state == "fixed":
            # With the state comes the position; an old one is kept by the service.
            if not self._fixed and self._searched:
                self._first = self._clock() - self._started
            self._fixed = True
        elif state == "searching":
            self._searched = True
        # Several changes arrive for each second: one picture a second is enough,
        # but a new state is shown at once.
        if state != self._shown_state:
            self._show()

    def _show_assist(self, choice=None):
        """`choice` while it is being saved; the saved one without."""
        state = {"available": self._assist.available(), "busy": choice is not None,
                 "choice": choice or self._assist.choice(), "updated": self._assist.updated()}
        if state != self._assistance:
            self._assistance = state
            self.assistChanged.emit()

    @Property("QVariantMap", notify=assistChanged)
    def assist(self):
        return self._assistance

    @Slot(str)
    def setAssist(self, wanted):
        if (not self._assistance["available"] or self._assistance["busy"]
                or wanted not in CHOICES or wanted == self._assist.choice()):
            return
        self._show_assist(wanted)

        def done(reason):
            self._show_assist()
            if reason is not None and not isinstance(reason, Refused):
                self.changeFailed.emit(reason)

        self._privileged(self, [self._assist.helper, "set", wanted], done)

    def _show(self):
        self._render()
        if not self._assistance["busy"]:
            self._show_assist()
        self.changed.emit()

    def _render(self):
        self._shown_state = self._values["State"]
        self._satellites = satellites(self._values["Satellites"])
        self._readings = readings(self._values, self._fixed)
        self._readings.update(self._status())

    def _status(self):
        state = self._values["State"]
        waited = int(self._clock() - self._started)
        seen = any(entry["tracked"] for entry in self._satellites)
        if self._error or state == "unavailable":
            title = "GPS is not available"
            text = "Restart the tablet and try again."
        elif state == "fixed":
            title = "Position found"
            text = (f"Found in {round(self._first)} seconds." if self._first is not None else
                    "Another app is using GPS, so the position was already known.")
        elif self._fixed:
            title, text = "Signal lost", "Showing the last position."
        else:
            title = f"Searching… {waited} s"
            text = ("Receiving satellites. Keep the tablet still." if seen else
                    "No satellites yet. Go outside or hold the tablet at a window."
                    if waited >= NO_SIGNAL_S else
                    "This can take up to a minute outdoors.")
        return {"title": title, "text": text, "systems": by_system(self._satellites)}

    active = Property(bool, lambda self: self._active, _set_active, notify=activeChanged)

    @Property("QVariantMap", notify=changed)
    def readings(self):
        return self._readings

    @Property("QVariantList", notify=changed)
    def satellites(self):
        return self._satellites

    @Property(bool, notify=changed)
    def found(self):
        return self._values["State"] == "fixed"

    @Property(bool, notify=changed)
    def failed(self):
        return bool(self._error) or self._values["State"] == "unavailable"

    @Property(str, notify=changed)
    def error(self):
        return self._error
