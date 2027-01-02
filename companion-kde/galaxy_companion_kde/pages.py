# SPDX-License-Identifier: MIT
"""The pages of the window: upstream's, in upstream's order, each under the
condition upstream's window (galaxy_companion/window.py, _build) gives it,
and four of our own, Display & touch, Encryption, Background apps and GPS.

Not here: upstream's GNOME page, which lists GNOME Shell extensions.  The
pages without a QML file belong to hardware or systems the Arch image for the
Galaxy Tab S9+ does not have; where one is shown anyway, it says so.
"""
from dataclasses import dataclass

from galaxy_companion import adb
from galaxy_companion import battery_info
from galaxy_companion import boot_core
from galaxy_companion import boot_sets
from galaxy_companion import charge_limit
from galaxy_companion import equalizer
from galaxy_companion import sensors
from galaxy_companion import sleep_mode
from galaxy_companion import subsystems
from galaxy_companion import update_bundle

from . import (background_apps_bridge, developer_bridge, display_bridge, encryption_bridge,
               gps_bridge)
from .i18n import _


@dataclass(frozen=True)
class Page:
    name: str
    title: str
    icon: str
    # The QML file under qml/; empty for a page this window does not have.
    component: str = ""


def _android_apps_shown():
    """Upstream shows the page while the subsystem is installed and on."""
    if not subsystems.android_supported()[0]:
        return False
    status = subsystems.android_status()
    return bool(status.installed and status.enabled and status.owner)


def _android_saved():
    """Dual boot needs a second system: without Android's saved boot images
    the page is left out.  It is back once there are some."""
    return any(boot_core.kind_of(name) == boot_core.ANDROID for name in boot_core.set_ids())


def available(device):
    """The pages this device gets, in sidebar order."""
    has = device.has
    x86, android = subsystems.x86_supported()[0], subsystems.android_supported()[0]
    # Upstream's page also shows the speaker protection, which this window
    # has on its Sound page.
    # Of the sleep mode it has only the way out of deep sleep
    # (developer_bridge.py), so without debugging and with the normal mode the
    # page would be empty.
    developer = (has("adb") and adb.available()) or (
        has("sleep-mode") and sleep_mode.available() and developer_bridge.read_sleep()["deepSleep"])
    # Upstream's other_page.has_options(): the charge limit lives on the
    # battery page when the device has one.
    other = (charge_limit.available() and not battery_info.available()) or has("bixby-key")
    candidates = (
        (True, Page("home", _("Home"), "go-home-symbolic", "HomePage.qml")),
        (has("spen") and (has("spen-dock") or has("spen-remote")),
         Page("pen", "S Pen", "input-tablet-symbolic", "PenPage.qml")),
        (has("keyboard-cover"),
         Page("keyboard", _("Cover keyboard"), "input-keyboard-symbolic", "KeyboardPage.qml")),
        (equalizer.available() or has("haptics"),
         Page("sound", _("Sound & vibration"), "audio-speakers-symbolic", "SoundPage.qml")),
        # Ours: upstream has touch sensitivity on System and nothing for the screen.
        (display_bridge.available(),
         Page("display", "Display & touch", "monitor-symbolic", "DisplayPage.qml")),
        (True, Page("system", _("System"), "preferences-system-symbolic", "SystemPage.qml")),
        (has("notification-led"), Page("led", "LED", "galaxy-companion-led-symbolic")),
        (boot_sets.available() and _android_saved(),
         Page("dualboot", _("Dualboot"), "drive-multidisk-symbolic", "DualbootPage.qml")),
        (has("fingerprint"),
         Page("fingerprint", _("Fingerprint"), "fingerprint-symbolic", "FingerprintPage.qml")),
        # Ours: the encrypted root of this tablet's Arch image.
        (encryption_bridge.available(),
         Page("encryption", "Encryption", "drive-harddisk-encrypted-symbolic",
              "EncryptionPage.qml")),
        (has("battery") and battery_info.available(),
         Page("battery", _("Battery"), "battery-good-symbolic", "BatteryPage.qml")),
        # Ours: applications that stand still while the screen is off.
        (background_apps_bridge.available(),
         Page("background-apps", "Background apps", "media-playback-pause-symbolic",
              "BackgroundAppsPage.qml")),
        (has("sensors") and sensors.available(),
         Page("sensors", _("Sensors"), "find-location-symbolic", "SensorsPage.qml")),
        # Ours: what the GPS receiver sees.
        (gps_bridge.available(), Page("gps", "GPS", "gps-symbolic", "GpsPage.qml")),
        (_android_apps_shown(), Page("android-apps", _("Android apps"), "phone-symbolic")),
        (x86 or android, Page("subsystems", _("Subsystems"), "applications-system-symbolic")),
        (developer, Page("developer", _("Developer"), "applications-engineering-symbolic",
                         "DeveloperPage.qml")),
        (other, Page("other", _("Other"), "view-more-symbolic")),
        (update_bundle.supported(),
         Page("updates", _("Updates"), "system-software-update-symbolic")),
    )
    return [page for shown, page in candidates if shown]
