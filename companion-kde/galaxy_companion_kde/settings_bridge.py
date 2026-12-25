# SPDX-License-Identifier: MIT
"""Galaxy Companion's own preferences: upstream's GSettings schema, which its
session service and its GTK window read too."""
from gi.repository import Gio, GLib
from PySide6.QtCore import Property, QObject, Signal, Slot

SCHEMA = "io.github.agcarbajo.GalaxyCompanion"


def open_settings():
    """The settings, or None where upstream's schema is not installed."""
    source = Gio.SettingsSchemaSource.get_default()
    if source is None or source.lookup(SCHEMA, True) is None:
        return None
    return Gio.Settings.new(SCHEMA)


class SettingsBridge(QObject):
    """`values` holds every key; a switch binds to values["some-key"] and
    writes through the setter of the key's type."""

    changed = Signal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._values = {key: settings.get_value(key).unpack()
                        for key in settings.props.settings_schema.list_keys()}
        settings.connect("changed", self._changed)

    def _changed(self, settings, key):
        self._values[key] = settings.get_value(key).unpack()
        self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def values(self):
        return self._values

    @Slot(str, bool)
    def setBoolean(self, key, value):
        self._settings.set_boolean(key, value)

    @Slot(str, int)
    def setInt(self, key, value):
        self._settings.set_int(key, value)

    @Slot(str, str)
    def setString(self, key, value):
        self._settings.set_string(key, value)


def targets(settings):
    """The application, key or command each "app", "key" and "command"
    action is for, by settings key."""
    return settings.get_value("action-targets").unpack()


def set_targets(settings, values):
    settings.set_value("action-targets", GLib.Variant("a{ss}", values))
