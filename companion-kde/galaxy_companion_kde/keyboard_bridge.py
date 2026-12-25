# SPDX-License-Identifier: MIT
"""Cover keyboard: the cover that is or was connected, and what its special
keys do (the Cover keyboard page of upstream's window.py)."""
from PySide6.QtCore import Property, QObject, Signal, Slot

from galaxy_companion import device

from .i18n import _
from .settings_bridge import set_targets, targets


def special_keys():
    """(key, title, subtitle) of upstream's KEYS."""
    return (
        ("galaxy-ai", "Galaxy AI", _("Galaxy Companion by default")),
        ("dex", "DeX", _("Maximize or restore the current window by default")),
        ("finder", "Finder", _("System search by default")),
        ("settings", _("Settings"), _("System Settings by default")),
        ("fn-f1", "Fn + F1", _("Files by default")),
        ("fn-f2", "Fn + F2", _("Web browser by default")),
        ("fn-f3", "Fn + F3", _("Terminal by default")),
        ("fn-f4", "Fn + F4", _("Applications by default")),
        ("fn-f5", "Fn + F5", _("Overview by default")),
        ("fn-f6", "Fn + F6", _("Home by default")),
        ("fn-f7", "Fn + F7", _("Brightness down by default")),
        ("fn-f8", "Fn + F8", _("Brightness up by default")),
        ("fn-f9", "Fn + F9", _("Mute by default")),
        ("fn-f10", "Fn + F10", _("Volume down by default")),
        ("fn-f11", "Fn + F11", _("Volume up by default")),
    )


def compatible_covers(profile):
    """The covers this device accepts, as the list names them."""
    covers = []
    for entry in profile.keyboard_cover.get("models", ()):
        details = [text for wanted, text in ((entry.get("ai_key"), _("AI key")),
                                             (entry.get("touchpad"), _("touchpad"))) if wanted]
        subtitle = entry["model"] + (" · " + ", ".join(details) if details else "")
        covers.append({"title": entry["name"], "subtitle": subtitle})
    return covers


class KeyboardBridge(QObject):
    changed = Signal()

    def __init__(self, hardware, settings, parent=None):
        super().__init__(parent)
        self._hardware = hardware
        self._settings = settings
        profile = device.current()
        self._ai_models = {entry["model"] for entry in profile.keyboard_cover.get("models", ())
                           if entry.get("ai_key")}
        self._features = {
            "keys": [{"setting": "key-" + key, "title": title, "subtitle": subtitle,
                      "aiKey": key == "galaxy-ai"} for key, title, subtitle in special_keys()],
            "covers": compatible_covers(profile),
            "coversDescription": _("These covers work with this {device}.").format(
                device=profile.name),
        }
        hardware.changed.connect(self.changed)
        for key in ("known-keyboard-model", "known-keyboard-name"):
            settings.connect("changed::" + key, lambda *_args: self.changed.emit())

    @Property("QVariantMap", constant=True)
    def features(self):
        return self._features

    @Property("QVariantMap", notify=changed)
    def cover(self):
        """The connected cover, else the one the service remembers."""
        state = self._hardware.client.state
        connected = state.keyboard_present and bool(state.keyboard_model)
        model = (state.keyboard_model if connected
                 else self._settings.get_string("known-keyboard-model"))
        name = (state.keyboard_name if connected
                else self._settings.get_string("known-keyboard-name"))
        connection = _("Connected") if connected else _("Disconnected")
        return {"known": bool(model), "connected": connected,
                "name": name or _("Samsung Book Cover Keyboard"),
                "detail": f"{model} · {connection}", "aiKey": model in self._ai_models}

    @Slot()
    def forget(self):
        self._settings.reset("known-keyboard-model")
        self._settings.reset("known-keyboard-name")

    @Slot()
    def restoreDefaults(self):
        for key, _title, _subtitle in special_keys():
            self._settings.reset("key-" + key)
        self._settings.reset("keyboard-source-codes")
        set_targets(self._settings, {key: value for key, value in targets(self._settings).items()
                                     if not key.startswith("key-")})
