# SPDX-License-Identifier: MIT
"""Plasma's own restart screen, the one of its application launcher and of
the power menu (packages/galaxy-companion-gts9p/power-menu.patch).  Plasma
asks there once more, closes the session and restarts; nothing here is
privileged or restarts anything itself."""
from gi.repository import Gio, GLib

BUS_NAME = "org.kde.LogoutPrompt"
OBJECT_PATH = "/LogoutPrompt"
TIMEOUT_MS = 10000


def show_restart_screen(done):
    """Calls done(None) once the screen was asked for, or done(reason)."""
    def answered(connection, result):
        try:
            connection.call_finish(result)
        except GLib.Error as error:
            done(error.message)
        else:
            done(None)

    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error as error:
        done(error.message)
        return
    bus.call(BUS_NAME, OBJECT_PATH, BUS_NAME, "promptReboot", None, None,
             Gio.DBusCallFlags.NONE, TIMEOUT_MS, None, answered)
