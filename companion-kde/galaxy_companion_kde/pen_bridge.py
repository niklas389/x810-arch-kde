# SPDX-License-Identifier: MIT
"""S Pen: where the pen is, its Bluetooth remote, what the digitizer reports,
and a box to try it in (the S Pen page of upstream's window.py and its
spen_info_ui.py)."""
from pathlib import Path

from PySide6.QtCore import Property, QEvent, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QPointingDevice

from galaxy_companion import device, spen_info
from galaxy_companion.spen_status import remote_status_phase

from . import UPSTREAM_LIB
from .background import BackgroundRead
from .i18n import _
from .polling import PolledBridge

REFRESH_MS = 2000
# Upstream's pictures of the pen in its silo, beside its library.
PICTURES = Path(UPSTREAM_LIB).parent.parent / "share" / "galaxy-companion"
TABLET_EVENTS = (QEvent.Type.TabletPress, QEvent.Type.TabletMove, QEvent.Type.TabletRelease)


def gestures():
    """(settings key, title, subtitle) of upstream's GESTURES."""
    rows = (
        ("single-press", _("Single press"), _("Press and release the S Pen button")),
        ("double-press", _("Double press"), _("Press the button twice")),
        ("long-press", _("Press and hold"), _("Keep the button pressed")),
        ("swipe-up", _("Swipe up"), _("Hold the button and move up")),
        ("swipe-down", _("Swipe down"), _("Hold the button and move down")),
        ("swipe-left", _("Swipe left"), _("Hold the button and move left")),
        ("swipe-right", _("Swipe right"), _("Hold the button and move right")),
        ("circle-clockwise", _("Clockwise circle"), _("Draw a clockwise circle in the air")),
        ("circle-counterclockwise", _("Counter-clockwise circle"),
         _("Draw a counter-clockwise circle")),
    )
    return [{"setting": "gesture-" + key, "title": title, "subtitle": subtitle}
            for key, title, subtitle in rows]


def remote_text(state, requested, pointer):
    """The line under the pen's state: how far its Bluetooth link is."""
    phase = remote_status_phase(
        bluetooth=state.bluetooth_available, enabled=requested,
        docked=state.pen_state == "docked", paired=state.pen_bluetooth_paired,
        connected=state.pen_bluetooth_connected, ready=state.gesture_available,
        pairing_active=state.pen_pairing_active)
    if phase == "ready":
        return (_("Connected and ready for pointer mode") if pointer
                else _("Connected and ready for air gestures"))
    return {
        "bluetooth-off": _("Bluetooth is off; remote gestures are unavailable"),
        "remote-off": _("Bluetooth remote features are off"),
        "preparing": _("Bluetooth connected · Preparing remote features"),
        "reconnecting": _("Paired · Reconnecting"),
        "sleeping": _("Paired · Insert the S Pen to reconnect"),
        "pairing": _("Pairing S Pen…"),
        "pairing-needed": _("Could not pair · Remove and reinsert S Pen"),
        "unpaired": _("Not paired · Insert the S Pen to pair"),
    }[phase]


def pen_text(state, remote_enabled):
    if not remote_enabled:
        return _("Inserted") if state.pen_state == "docked" else _("Not inserted")
    return {
        "docked": _("Docked and charging") if state.pen_charging else _("Docked"),
        "nearby": _("Connected"),
        "paired": _("Insert the S Pen to reconnect it"),
        "unpaired": _("Not paired"),
        "unavailable": _("Hardware service unavailable"),
    }.get(state.pen_state, _("Unknown state"))


def battery(state):
    if state.pen_battery >= 0:
        return {"icon": "battery-good-symbolic", "level": state.pen_battery,
                "text": f"{state.pen_battery}%",
                "note": _("Last measured level") if state.pen_state == "paired" else ""}
    return {"icon": "battery-missing-symbolic", "level": 0, "text": _("Unknown"),
            "note": _("Insert the S Pen to read its battery")}


def picture(orientation):
    name = "spen-tip-right.svg" if orientation == "tip-right" else "spen-tip-left.svg"
    path = PICTURES / name
    return QUrl.fromLocalFile(str(path)).toString() if path.is_file() else ""


def info_rows(profile, state, silo, static):
    """The Information group: what the digitizer and the silo report.  Rows
    without a value are left out."""
    settings = profile.spen
    docked = silo.get("docked")
    bluetooth = pen_battery = None
    if profile.has("spen-remote"):
        if not state.bluetooth_available:
            bluetooth = _("Bluetooth is off")
        elif state.pen_bluetooth_connected:
            bluetooth = _("Connected")
        elif state.pen_bluetooth_paired:
            bluetooth = _("Paired, not connected")
        else:
            bluetooth = _("Not paired")
        pen_battery = f"{state.pen_battery} %" if state.pen_battery >= 0 else None
    digitizer = settings.get("digitizer_input", "Wacom EMR Digitizer")
    if static.get("module_version"):
        digitizer = _("{name}, module {version}").format(
            name=digitizer, version=static["module_version"])
    grid = static.get("grid")
    rows = (
        (_("Pen"), settings.get("model") or _("S Pen")),
        (_("Dock"), {"1": _("Attached"), "0": _("Detached")}.get(docked)),
        (_("Charging"), {"charging": _("Charging"), "full": _("Fully charged"),
                         "not-charging": _("Not charging")}.get(
                             silo.get("charging") if docked == "1" else None)),
        (_("Position on the dock"), {"upside": _("Tip to the left"),
                                     "downside": _("Tip to the right")}.get(
                                         silo.get("orientation") if docked == "1" else None)),
        (_("Bluetooth"), bluetooth),
        (_("Battery"), pen_battery),
        (_("Pressure levels"),
         static.get("pressure_levels") and f"{static['pressure_levels']:,}"),
        (_("Tilt"), static.get("tilt") and _("Yes, ±{range} steps").format(range=static["tilt"])),
        (_("Digitizer grid"), grid and f"{grid[0]:,} × {grid[1]:,}"),
        (_("Digitizer"), digitizer if static.get("present") else _("Not found")),
    )
    return [{"title": title, "value": value} for title, value in rows if value]


def readout(touching, pressure, tilt_x, tilt_y, button, eraser):
    """What the pen reports, under the box it is tried in."""
    parts = [_("Touching") if touching else _("Hovering"),
             _("pressure {percent} %").format(percent=round(pressure * 100)),
             _("tilt {x}°, {y}°").format(x=round(tilt_x), y=round(tilt_y)),
             _("button pressed") if button else _("button up")]
    if eraser:
        parts.append(_("eraser"))
    return " · ".join(parts)


class PenBridge(PolledBridge):
    changed = Signal()
    infoChanged = Signal()
    # Scene position, pressure 0-1, phase ("down", "move" or "up"), readout.
    stylus = Signal(float, float, float, str, str)

    def __init__(self, hardware, settings, parent=None):
        super().__init__(REFRESH_MS, parent)
        self._hardware = hardware
        self._settings = settings
        self._profile = device.current()
        self._features = {"dock": self._profile.has("spen-dock"),
                          "remote": self._profile.has("spen-remote"),
                          "gestures": gestures()}
        self._silo = {}
        self._static = {}
        self._touching = False
        self._silo_reader = BackgroundRead(spen_info.silo, self)
        self._silo_reader.finished.connect(self._silo_read)
        self._static_reader = BackgroundRead(spen_info.info, self)
        self._static_reader.finished.connect(self._static_read)
        hardware.changed.connect(self._hardware_changed)
        for key in ("spen-remote-enabled", "spen-remote-mode"):
            settings.connect("changed::" + key, lambda *_args: self.changed.emit())

    def watch(self, window):
        """The pen's pressure, tilt and button reach the window as tablet
        events, which Qt Quick's own handlers pass on only in part."""
        window.installEventFilter(self)

    def eventFilter(self, _watched, event):
        if event.type() in TABLET_EVENTS and self.active:
            # The tip is the left button.  A press or release is not the
            # tip's by itself: the side button, pressed in the air, sends
            # them too.
            touching = bool(event.buttons() & Qt.MouseButton.LeftButton)
            phase = "move" if touching == self._touching else "down" if touching else "up"
            self._touching = touching
            side_button = bool(event.buttons() & (Qt.MouseButton.MiddleButton
                                                  | Qt.MouseButton.RightButton))
            eraser = event.pointerType() == QPointingDevice.PointerType.Eraser
            position = event.position()
            self.stylus.emit(position.x(), position.y(), event.pressure(), phase, readout(
                self._touching, event.pressure(), event.xTilt(), event.yTilt(), side_button,
                eraser))
        return False

    def refresh(self):
        self._silo_reader.start()
        # The axes do not change; read again only while the digitizer was
        # missing.
        if not self._static.get("present"):
            self._static_reader.start()

    def _silo_read(self, silo):
        self._silo = silo
        self.infoChanged.emit()

    def _static_read(self, static):
        self._static = static
        self.infoChanged.emit()

    def _hardware_changed(self):
        self.changed.emit()
        self.infoChanged.emit()

    def _state(self):
        return self._hardware.client.state

    def _requested(self):
        return self._settings.get_boolean("spen-remote-enabled")

    def _pointer(self):
        return self._settings.get_string("spen-remote-mode") == "pointer"

    @Property("QVariantMap", constant=True)
    def features(self):
        return self._features

    @Property("QVariantMap", notify=changed)
    def status(self):
        state = self._state()
        return {
            "pen": pen_text(state, state.bluetooth_available and self._requested()),
            "remote": remote_text(state, self._requested(), self._pointer()),
            "picture": picture(state.pen_orientation),
            "battery": battery(state),
        }

    @Property("QVariantMap", notify=changed)
    def remote(self):
        """Which of the remote's rows and groups apply right now."""
        bluetooth = self._state().bluetooth_available
        enabled = bluetooth and self._requested() and self._features["remote"]
        pointer = self._pointer()
        return {"bluetooth": bluetooth, "enabled": enabled, "pointer": pointer,
                "gestures": enabled and not pointer, "pointerMode": enabled and pointer}

    @Property("QVariantList", notify=infoChanged)
    def info(self):
        return info_rows(self._profile, self._state(), self._silo, self._static)

    @Property(str, constant=True)
    def readoutHint(self):
        return _("Bring the S Pen to the box")

    @Slot(bool)
    def setRemoteEnabled(self, enabled):
        if self._state().bluetooth_available:
            self._settings.set_boolean("spen-remote-enabled", enabled)

    @Slot(bool)
    def setPointerMode(self, pointer):
        self._settings.set_string("spen-remote-mode", "pointer" if pointer else "gestures")
