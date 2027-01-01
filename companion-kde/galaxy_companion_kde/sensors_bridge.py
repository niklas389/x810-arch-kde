# SPDX-License-Identifier: MIT
"""Sensors: compass, accelerometer, gyroscope, magnetometer and ambient light (upstream's
sensors_page.py).  The streams are upstream's, one ssccli process each, and
run only while the page is on screen."""
import time

from PySide6.QtCore import Property, QObject, QTimer, Signal

from galaxy_companion import sensors

from .i18n import _

LABEL_MS = 200
DIAL_MS = 100
STREAMS = ("compass", "accelerometer", "gyroscope", "magnetometer", "light")


def point(degrees):
    labels = {"N": _("N"), "NE": _("NE"), "E": _("E"), "SE": _("SE"),
              "S": _("S"), "SW": _("SW"), "W": _("W"), "NW": _("NW")}
    return labels[sensors.compass_point(degrees)]


def readings(latest, light):
    """The page's labels for the latest smoothed values and the light sensor."""
    waiting = _("Waiting for the sensor…")
    compass = latest.get("compass")
    accel = latest.get("accelerometer")
    mag = latest.get("magnetometer")
    gyro = latest.get("gyroscope")
    if gyro is not None:
        gyro = sensors.degrees_per_second(gyro)
    heading = sensors.normalise_heading(compass[0]) if compass is not None else None
    orientations = {"normal": _("Normal"), "bottom-up": _("Upside down"),
                    "left-up": _("Left side up"), "right-up": _("Right side up"),
                    "undefined": _("Flat")}
    # From the sensor itself: iio-sensor-proxy reports only lasting changes.
    level = latest.get("light")
    return {
        "heading": f"{heading:.0f}° {point(heading)}" if heading is not None else waiting,
        "accelerometer": ("  ".join(f"{v:+.2f}" for v in accel)
                          if accel is not None else waiting),
        "acceleration": f"{sensors.magnitude(accel):.2f} m/s²" if accel is not None else "—",
        "orientation": orientations.get(light.orientation() if light is not None else None, "—"),
        "gyroscope": "  ".join(f"{v:+.1f}" for v in gyro) if gyro is not None else waiting,
        "rotation": f"{sensors.magnitude(gyro):.1f} °/s" if gyro is not None else "—",
        "magnetometer": "  ".join(f"{v:+.0f}" for v in mag) if mag is not None else waiting,
        "field": f"{sensors.magnitude(mag):.0f} µT" if mag is not None else "—",
        "light": (f"{level[0]:.0f} lux" if level is not None else
                  waiting if light is not None and light.available() else _("Not available")),
    }


class SensorsBridge(QObject):
    activeChanged = Signal()
    readingsChanged = Signal()
    headingChanged = Signal()

    def __init__(self, parent=None, stream=sensors.SensorStream, light=sensors.LightLevel):
        super().__init__(parent)
        self._new_stream, self._new_light = stream, light
        # Made when the page is first shown: the light level is a D-Bus call.
        self._streams = None
        self._light = None
        self._latest = {}
        self._smoothers = {name: sensors.Smoother(circular=name == "compass")
                           for name in STREAMS}
        self._readings = readings({}, None)
        self._labels = QTimer(self, interval=LABEL_MS)
        self._labels.timeout.connect(self._show)
        self._dial = QTimer(self, interval=DIAL_MS)
        self._dial.timeout.connect(self.headingChanged)

    def _store(self, name, values):
        smoother = self._smoothers[name]
        smoother.add(values, time.monotonic())
        self._latest[name] = smoother.value()

    def _show(self):
        self._readings = readings(self._latest, self._light)
        self.readingsChanged.emit()

    def _active(self):
        return self._labels.isActive()

    def _set_active(self, active):
        if active == self._labels.isActive():
            return
        if active:
            if self._streams is None:
                self._streams = [
                    self._new_stream(name, lambda values, name=name: self._store(name, values))
                    for name in STREAMS]
                self._light = self._new_light()
            for stream in self._streams:
                stream.start()
            self._light.claim()
            self._labels.start()
            self._dial.start()
            self._show()
        else:
            self._labels.stop()
            self._dial.stop()
            for stream in self._streams:
                stream.stop()
            self._light.release()
        self.activeChanged.emit()

    active = Property(bool, _active, _set_active, notify=activeChanged)

    @Property("QVariantMap", notify=readingsChanged)
    def readings(self):
        return self._readings

    @Property(bool, notify=headingChanged)
    def hasHeading(self):
        return self._latest.get("compass") is not None

    @Property(float, notify=headingChanged)
    def heading(self):
        """Degrees clockwise from magnetic north to the tablet's top edge."""
        compass = self._latest.get("compass")
        return sensors.normalise_heading(compass[0]) if compass is not None else 0.0
