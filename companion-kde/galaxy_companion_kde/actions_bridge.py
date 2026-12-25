# SPDX-License-Identifier: MIT
"""What a hardware button, a cover key or an S Pen gesture does: upstream's
action list, and the application, key or command some actions need."""
from gi.repository import Gio, GioUnix
from PySide6.QtCore import Property, QObject, Signal, Slot

from galaxy_companion.actions import action_for, action_label, actions_for

from . import keys
from .i18n import _
from .settings_bridge import set_targets, targets

# The settings that hold an action, by the prefix upstream gives them.
PREFIXES = ("button-", "key-", "gesture-")
# Actions that are for something: stored in the setting only with a target.
WITH_TARGET = ("app", "key", "command")
# Upstream's icon names that Breeze spells differently.
BREEZE_ICONS = {"application-x-executable-symbolic": "application-x-executable"}


def icon_source(icon, fallback="application-x-executable"):
    """A name or a file for Kirigami.Icon from an application's GIcon."""
    if isinstance(icon, Gio.ThemedIcon) and icon.get_names():
        return icon.get_names()[0]
    if isinstance(icon, Gio.FileIcon) and icon.get_file().get_path():
        return icon.get_file().get_path()
    return fallback


def installed_application(desktop_id):
    """The application of a desktop file, or None when it is not installed."""
    try:
        return GioUnix.DesktopAppInfo.new(desktop_id)
    except TypeError:  # PyGObject's answer for a constructor that found nothing
        return None


def installed_applications():
    """The applications a launcher shows, by name, as upstream's chooser
    lists them."""
    shown = sorted((app for app in Gio.AppInfo.get_all() if app.should_show() and app.get_id()),
                   key=lambda app: app.get_display_name().casefold())
    return [{"id": app.get_id(), "name": app.get_display_name(),
             "icon": icon_source(app.get_icon())} for app in shown]


def shown_action(setting, action_id, target):
    """The chosen action as its row shows it: an application by its own name
    and icon, a key by its label."""
    action = action_for(setting, action_id)
    shown = {"action": action.action_id, "label": action_label(setting, action_id),
             "icon": BREEZE_ICONS.get(action.icon_name, action.icon_name), "target": target}
    if action_id == "app" and target:
        app = installed_application(target)
        if app is not None:
            shown["label"] = app.get_display_name()
            shown["icon"] = icon_source(app.get_icon(), shown["icon"])
    elif action_id == "key" and target:
        shown["label"] = keys.chord_label(target)
    return shown


class ActionsBridge(QObject):
    changed = Signal()

    def __init__(self, settings, parent=None, applications=installed_applications):
        super().__init__(parent)
        self._settings = settings
        self._applications = applications
        self._names = [key for key in settings.props.settings_schema.list_keys()
                       if key.startswith(PREFIXES)]
        self._key_rows = [
            [{"label": _(label), "code": code, "modifier": code in keys.MODIFIERS,
              "width": keys.key_width(label)}
             for label, code in row]
            for row in keys.KEY_ROWS]
        self._read()
        settings.connect("changed", self._setting_changed)

    def _read(self):
        chosen = targets(self._settings)
        self._shown = {
            name: shown_action(name, self._settings.get_string(name), chosen.get(name, ""))
            for name in self._names}

    def _setting_changed(self, _settings, key):
        if key == "action-targets" or key in self._shown:
            self._read()
            self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def shown(self):
        """{setting: {action, label, icon, target}}."""
        return self._shown

    @Property("QVariantList", constant=True)
    def keyRows(self):
        return self._key_rows

    @Slot(str, result="QVariantList")
    def choices(self, setting):
        return [{"action": action.action_id, "label": _(action.label),
                 "icon": BREEZE_ICONS.get(action.icon_name, action.icon_name),
                 "needsTarget": action.action_id in WITH_TARGET}
                for action in actions_for(setting)]

    @Slot(result="QVariantList")
    def applications(self):
        return self._applications()

    @Slot(str, str)
    def choose(self, setting, action_id):
        """An action that needs nothing more."""
        self._settings.set_string(setting, action_id)

    @Slot(str, str, str)
    def chooseWithTarget(self, setting, action_id, target):
        """"app" with a desktop file id, "key" with a chord, "command" with a
        command line.  Nothing is saved without a target."""
        target = target.strip()
        if action_id == "key" and not keys.parse_chord(target):
            return
        if not target:
            return
        chosen = targets(self._settings)
        chosen[setting] = target
        set_targets(self._settings, chosen)
        self._settings.set_string(setting, action_id)

    @Slot("QVariantList", int, result=str)
    def chord(self, modifiers, key):
        return keys.chord(modifiers, key)

    @Slot(str, result=str)
    def chordLabel(self, value):
        return keys.chord_label(value)

    @Slot(str, result="QVariantMap")
    def splitChord(self, value):
        modifiers, key = keys.split_chord(value)
        return {"modifiers": modifiers, "key": key}

    @Slot(int, int, result="QVariantMap")
    def physicalKey(self, qt_key, scan_code):
        """{kind: "modifier" or "key", code}; empty for a key without a code."""
        pressed = keys.physical_key(qt_key, scan_code)
        return {"kind": pressed[0], "code": pressed[1]} if pressed else {}
