# SPDX-License-Identifier: MIT
"""Starts the window: one bridge for each part of it, registered with QML as
singletons of the GalaxyCompanion module."""
import os
from pathlib import Path
import sys

from PySide6.QtCore import QAbstractEventDispatcher, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterSingletonInstance
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from . import VERSION
from .actions_bridge import ActionsBridge
from .app_bridge import AppBridge
from .background_apps_bridge import BackgroundAppsBridge
from .battery_bridge import BatteryBridge
from .developer_bridge import DeveloperBridge
from .display_bridge import DisplayBridge
from .dualboot_bridge import DualbootBridge
from .encryption_bridge import EncryptionBridge
from .fingerprint_bridge import FingerprintBridge
from .gps_bridge import GpsBridge
from .hardware_service import HardwareService
from .home_bridge import HomeBridge
from .keyboard_bridge import KeyboardBridge
from .pen_bridge import PenBridge
from .sensors_bridge import SensorsBridge
from .settings_bridge import SCHEMA, SettingsBridge, open_settings
from .sound_bridge import SoundBridge
from .speaker_protection_bridge import SpeakerProtectionBridge
from .system_bridge import SystemBridge

QML_MODULE = "GalaxyCompanion"
DESKTOP_FILE = "galaxy-companion-kde"


def qml_directory():
    """qml/ beside this package in a checkout, else where the package puts it."""
    checkout = Path(__file__).resolve().parent.parent / "qml"
    return checkout if checkout.is_dir() else Path("/usr/share/galaxy-companion-kde/qml")


def register(bridges):
    for name, bridge in bridges.items():
        qmlRegisterSingletonInstance(type(bridge), QML_MODULE, 1, 0, name, bridge)


def runs_glib_loop():
    """Upstream's modules answer through GLib's main loop (GSettings, D-Bus
    proxies, GLib.idle_add), so Qt has to be running that loop."""
    return "Glib" in QAbstractEventDispatcher.instance().metaObject().className()


def main(argv):
    # Set, it would make Qt run a loop of its own instead of GLib's.
    os.environ.pop("QT_NO_GLIB", None)
    # A QApplication, not a QGuiApplication: Plasma's Qt Quick style draws
    # its controls with the widget style.
    application = QApplication(argv)
    application.setApplicationName(DESKTOP_FILE)
    application.setApplicationDisplayName("Galaxy Companion")
    application.setApplicationVersion(VERSION)
    application.setDesktopFileName(DESKTOP_FILE)
    application.setWindowIcon(QIcon.fromTheme("io.github.agcarbajo.GalaxyCompanion"))
    if not os.environ.get("QT_QUICK_CONTROLS_STYLE"):
        QQuickStyle.setStyle("org.kde.desktop")
    if not runs_glib_loop():
        print("galaxy-companion-kde: this Qt does not run GLib's main loop, which "
              "Galaxy Companion's logic needs", file=sys.stderr)
        return 1
    settings = open_settings()
    if settings is None:
        print(f"galaxy-companion-kde: the settings schema {SCHEMA} of the galaxy-companion "
              "package is not installed", file=sys.stderr)
        return 1

    app = AppBridge(application)
    hardware = HardwareService(application)
    pen = PenBridge(hardware, settings, application)
    register({
        "App": app,
        "Preferences": SettingsBridge(settings, application),
        "Hardware": hardware,
        "Actions": ActionsBridge(settings, application),
        "Home": HomeBridge(app.pages, application),
        "Pen": pen,
        "CoverKeyboard": KeyboardBridge(hardware, settings, application),
        "Sound": SoundBridge(application),
        "SpeakerProtection": SpeakerProtectionBridge(application),
        "Display": DisplayBridge(application),
        "System": SystemBridge(application),
        "Dualboot": DualbootBridge(application),
        "Fingerprint": FingerprintBridge(application),
        "Encryption": EncryptionBridge(application),
        "Battery": BatteryBridge(application),
        "BackgroundApps": BackgroundAppsBridge(application),
        "Sensors": SensorsBridge(application),
        "Gps": GpsBridge(application),
        "Developer": DeveloperBridge(application),
    })
    engine = QQmlApplicationEngine()
    engine.load(QUrl.fromLocalFile(str(qml_directory() / "Main.qml")))
    if not engine.rootObjects():
        return 1
    pen.watch(engine.rootObjects()[0])
    return application.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
