# SPDX-License-Identifier: MIT
"""Sensors: compass, accelerometer, gyroscope, magnetometer and ambient light (upstream's
sensors_page.py).  The streams are upstream's, one ssccli process each, and
run only while the page is on screen."""
import math
import time
from collections import deque

from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal

from galaxy_companion import sensors

from .i18n import _

LABEL_MS = 200
DIAL_MS = 16
DIAL_STEP = 0.1  # degrees; less is not redrawn
STREAMS = ("compass", "accelerometer", "gyroscope", "magnetometer", "light")


def point(degrees):
    labels = {"N": _("N"), "NE": _("NE"), "E": _("E"), "SE": _("SE"),
              "S": _("S"), "SW": _("SW"), "W": _("W"), "NW": _("NW")}
    return labels[sensors.compass_point(degrees)]


def turn(degrees):
    """The same angle between -180 and 180: the short way round."""
    return (degrees + 180.0) % 360.0 - 180.0


class Heading:
    """The compass's heading, turned by the gyroscope in between.

    The compass gives about five headings a second, and sometimes two at once
    after a pause; the gyroscope gives a hundred turns.  So the gyroscope moves
    the dial, and the compass says where it has to be: fully at rest, and the
    less the faster the tablet turns, because its heading is then an old one.
    Without a gyroscope the dial glides from one heading to the next.
    """

    DELAY = 0.1  # seconds from a heading to its arrival
    EASE = 0.25  # seconds in which the dial makes up most of a difference
    TRUST_RATE = 15.0  # degrees per second at which the compass counts half
    LONGEST_STEP = 0.1  # seconds; a longer gap in the gyroscope is not bridged

    def __init__(self):
        self.reset()

    def reset(self):
        self._turned = 0.0  # by the gyroscope alone, since the start
        self._trail = deque(maxlen=64)  # (time, turned), to look back DELAY
        self._offset = None  # from there to the heading shown
        self._wanted = 0.0  # the offset the compass asks for
        self._rate = 0.0
        self._last_turn = self._last_value = None

    def add_turn(self, gyro, accel, now):
        """Radians per second about the tablet's axes, and which way is up."""
        size = math.sqrt(sum(v * v for v in accel))
        if size < 1.0:
            return  # falling: no up
        # Counter-clockwise seen from above is positive, a heading is clockwise.
        self._rate = -math.degrees(sum(g * a for g, a in zip(gyro, accel)) / size)
        if self._last_turn is not None:
            self._turned += self._rate * min(now - self._last_turn, self.LONGEST_STEP)
        self._last_turn = now
        self._trail.append((now, self._turned))

    def add_compass(self, degrees, now):
        then = self._turned
        for when, turned in reversed(self._trail):
            then = turned
            if when <= now - self.DELAY:
                break
        if self._offset is None:
            self._offset = self._wanted = degrees - then
            self._last_value = now
            return
        turning = self._last_turn is not None and now - self._last_turn < self.LONGEST_STEP
        trust = 1.0 / (1.0 + (self._rate / self.TRUST_RATE) ** 2) if turning else 1.0
        self._wanted += trust * turn(degrees - then - self._wanted)

    def value(self, now):
        """Degrees clockwise from magnetic north, 0 to 360, or None."""
        if self._offset is None:
            return None
        share = 1.0 - math.exp(-max(0.0, now - self._last_value) / self.EASE)
        self._offset += share * (self._wanted - self._offset)
        self._last_value = now
        return (self._turned + self._offset) % 360.0


def readings(latest, light, heading=None):
    """The page's labels for the latest smoothed values and the light sensor."""
    waiting = _("Waiting for the sensor…")
    accel = latest.get("accelerometer")
    mag = latest.get("magnetometer")
    gyro = latest.get("gyroscope")
    if gyro is not None:
        gyro = sensors.degrees_per_second(gyro)
    orientations = {"normal": _("Normal"), "bottom-up": _("Upside down"),
                    "left-up": _("Left side up"), "right-up": _("Right side up"),
                    "undefined": _("Flat")}
    # From the sensor itself: iio-sensor-proxy reports only lasting changes.
    level = latest.get("light")
    return {
        "heading": f"{round(heading) % 360}° {point(heading)}" if heading is not None else waiting,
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
        self._smoothers = {name: sensors.Smoother() for name in STREAMS if name != "compass"}
        self._heading = Heading()
        self._shown = None
        self._readings = readings({}, None)
        self._labels = QTimer(self, interval=LABEL_MS)
        self._labels.timeout.connect(self._show)
        self._dial = QTimer(self, interval=DIAL_MS, timerType=Qt.TimerType.PreciseTimer)
        self._dial.timeout.connect(self._turn)

    def _turn(self):
        heading = self._heading.value(time.monotonic())
        if heading is None or (self._shown is not None and
                               abs(turn(heading - self._shown)) < DIAL_STEP):
            return
        self._shown = heading
        self.headingChanged.emit()

    def _store(self, name, values):
        now = time.monotonic()
        if name == "compass":
            self._heading.add_compass(values[0], now)
            return
        if name == "gyroscope" and "accelerometer" in self._latest:
            self._heading.add_turn(values, self._latest["accelerometer"], now)
        smoother = self._smoothers[name]
        smoother.add(values, now)
        self._latest[name] = smoother.value()

    def _show(self):
        self._readings = readings(self._latest, self._light, self._shown)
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
            # What was turned while nobody looked is not known.
            self._heading.reset()
            self._shown = None
            self.headingChanged.emit()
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
        return self._shown is not None

    @Property(float, notify=headingChanged)
    def heading(self):
        """Degrees clockwise from magnetic north to the tablet's top edge."""
        return self._shown if self._shown is not None else 0.0
