# SPDX-License-Identifier: MIT
"""The window's own parts: pages, translations, the helper runner, and the
QML itself loaded without a screen."""
import ast
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile
import unittest
from unittest import mock

from PySide6.QtCore import QEvent, QPointF, Qt, QtMsgType, QUrl, qInstallMessageHandler
from PySide6.QtGui import QIcon, QPointingDevice, QTabletEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from tests.fake_tablet import (GPS_SKY, FakeAssist, FakeBoot, FakeEncryption, FakeFingerprintManager,
                               FakeHardwareClient, FakeReceiver, FakeLight, FakeTablet, application, pause,
                               sensor_stream, settle, wait_for, wait_until)
from tests import upstream_source
from tests.test_app_freeze import details
from tests.test_display import FakeBrightness, FakeColour, FakeRefresh, FakeStill
from tests.test_hardware import DOCKED
from tests.test_system import FakeTorchService

from galaxy_companion import adb, boot_core
from galaxy_companion import device
from galaxy_companion import i18n as upstream_i18n
from galaxy_companion.hardware import HardwareState

from galaxy_companion_kde import boot_check, hardware_service, helper, i18n, main, pages
from galaxy_companion_kde.actions_bridge import BREEZE_ICONS, ActionsBridge
from galaxy_companion_kde.app_bridge import AppBridge
from galaxy_companion_kde import app_freeze
from galaxy_companion_kde.background_apps_bridge import BackgroundAppsBridge
from galaxy_companion_kde.battery_bridge import BatteryBridge
from galaxy_companion_kde.developer_bridge import DeveloperBridge
from galaxy_companion_kde.display_bridge import DisplayBridge
from galaxy_companion_kde.dualboot_bridge import DualbootBridge
from galaxy_companion_kde.encryption_bridge import EncryptionBridge
from galaxy_companion_kde.fingerprint_bridge import FingerprintBridge
from galaxy_companion_kde.gps_bridge import GpsBridge
from galaxy_companion_kde.hardware_service import HardwareService
from galaxy_companion_kde.home_bridge import HomeBridge
from galaxy_companion_kde.keyboard_bridge import KeyboardBridge
from galaxy_companion_kde.pen_bridge import PenBridge
from galaxy_companion_kde.sensors_bridge import SensorsBridge
from galaxy_companion_kde.settings_bridge import SettingsBridge, targets
from galaxy_companion_kde.sound_bridge import SoundBridge
from galaxy_companion_kde.speaker_protection_bridge import SpeakerProtectionBridge
from galaxy_companion_kde.system_bridge import SystemBridge

QML = Path(__file__).resolve().parent.parent / "qml"
# Warnings that come from the libraries, not from this application.
# Kirigami's PageRow creates every pushed page under a non-visual parent
# before it inserts it, and Qt warns about that each time.
PAGE_ROW_WARNING = "Created graphical object was not placed in the graphics scene"
# Loading kirigami-addons' About page under PySide6 gives these two, whatever
# data the page is given.
ABOUT_PAGE_WARNINGS = (
    "QObject::installEventFilter(): Cannot filter events for objects in a different thread.",
    '""',
)


class Pages(unittest.TestCase):
    def test_tab_s9_plus_pages_in_upstream_order(self):
        with FakeTablet():
            names = [page.name for page in pages.available(device.current())]
        self.assertEqual(names, ["home", "pen", "keyboard", "sound", "display", "system", "dualboot",
                                 "fingerprint", "encryption", "battery", "background-apps",
                                 "sensors", "gps", "developer"])

    def test_no_dual_boot_page_without_a_saved_android(self):
        with FakeTablet(), mock.patch.object(boot_core, "set_ids", lambda: ["ubuntu"]):
            names = [page.name for page in pages.available(device.current())]
        self.assertNotIn("dualboot", names)

    def test_no_encryption_page_without_its_command(self):
        with FakeTablet() as tablet:
            tablet.encryption_command.unlink()
            names = [page.name for page in pages.available(device.current())]
        self.assertNotIn("encryption", names)

    def test_no_developer_page_with_nothing_on_it(self):
        """The Arch image: no adb daemon, and the normal sleep mode."""
        with FakeTablet() as tablet, mock.patch.object(adb, "available", lambda: False):
            self.assertNotIn("developer", [page.name for page in pages.available(device.current())])
            # Left on, deep sleep needs the page's way out.
            tablet.deep_flag.touch()
            self.assertIn("developer", [page.name for page in pages.available(device.current())])

    def test_every_page_of_the_tab_s9_plus_has_its_qml(self):
        with FakeTablet():
            for page in pages.available(device.current()):
                self.assertTrue(page.component, page.name)
                self.assertTrue((QML / page.component).is_file(), page.component)

    def test_every_icon_is_in_breeze_or_upstream_s_package(self):
        application()
        with FakeTablet() as tablet:
            names = {page.icon for page in pages.available(device.current())}
            actions = ActionsBridge(tablet.settings)
            for setting in ("button-power-hold", "key-dex", "gesture-swipe-up"):
                names.update(choice["icon"] for choice in actions.choices(setting))
        literal = re.compile(r'(?:icon\.name|source|iconName): "([a-z0-9-]+)"')
        for path in sorted(QML.glob("*.qml")):
            names.update(literal.findall(path.read_text()))
        for source in sorted((QML.parent / "galaxy_companion_kde").glob("*_bridge.py")):
            names.update(re.findall(r'"([a-z-]+-symbolic|dialog-warning|dialog-error)"', source.read_text()))
        names -= set(BREEZE_ICONS)  # upstream's names for them
        self.assertGreater(len(names), 50)
        missing = sorted(name for name in names if QIcon.fromTheme(name).isNull())
        self.assertEqual(missing, [])
        # A name the theme lacks is answered with a shorter one: for
        # "video-display-symbolic" Breeze gave the coloured "video-display",
        # the only coloured icon in the sidebar.  So the files themselves.
        files = {path.stem for icons in QIcon.themeSearchPaths() for theme in ("breeze", "hicolor")
                 for path in Path(icons, theme).rglob("*.svg")}
        self.assertEqual(sorted(names - files), [])


class EventLoop(unittest.TestCase):
    def test_qt_runs_glib_s_loop(self):
        application()
        self.assertTrue(main.runs_glib_loop())


class Translations(unittest.TestCase):
    def test_language_follows_the_locale(self):
        self.assertEqual(i18n.language_for(["de-DE", "en-US"]), "de")
        self.assertEqual(i18n.language_for(["pt_BR"]), "pt")
        self.assertEqual(i18n.language_for(["en-GB", "de"]), "en")
        self.assertEqual(i18n.language_for(["ja-JP"]), "en")
        self.assertEqual(i18n.language_for([]), "en")

    def test_every_translated_string_is_upstream_s(self):
        """App.tr() and _() only help for a text upstream has, letter for
        letter."""
        known = upstream_source.texts()
        in_qml = re.compile(r'App\.tr\(("(?:[^"\\]|\\.)*")\)')
        for path in sorted(QML.glob("*.qml")):
            for quoted in in_qml.findall(path.read_text()):
                # The escapes QML and JSON share.
                self.assertIn(json.loads(quoted), known, path.name)
        for path in sorted((QML.parent / "galaxy_companion_kde").glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_":
                    for text in ([node.args[0].value] if isinstance(node.args[0], ast.Constant)
                                 else []):
                        self.assertIn(text, known, path.name)

    def test_a_table_s_language_is_used(self):
        with mock.patch.object(upstream_i18n, "_language", "de"):
            self.assertEqual(i18n._("Battery"), "Akku")

    def test_no_translated_string_is_built_from_parts(self):
        """App.tr("a" + "b") would look up nothing."""
        for path in sorted(QML.glob("*.qml")):
            self.assertIsNone(re.search(r'App\.tr\((?!"(?:[^"\\]|\\.)*"\))', path.read_text()),
                              path.name)


class Helper(unittest.TestCase):
    def test_failure_reasons(self):
        self.assertIsNone(helper.failure(0, False, ""))
        self.assertEqual(helper.failure(1, False, "this device has no charge limit"),
                         "this device has no charge limit")
        self.assertEqual(helper.failure(3, False, ""), "something went wrong (code 3)")
        self.assertEqual(helper.failure(126, False, ""), "not authorized")
        self.assertEqual(helper.failure(0, True, ""), "something went wrong")

    def run_with_fake_pkexec(self, argv, typed=None):
        """pkexec replaced by a script that just runs the command."""
        application()
        with tempfile.TemporaryDirectory() as directory:
            pkexec = Path(directory) / "pkexec"
            pkexec.write_text('#!/bin/sh\nexec "$@"\n')
            pkexec.chmod(pkexec.stat().st_mode | stat.S_IXUSR)
            results = []
            with mock.patch.dict("os.environ", {"PATH": f"{directory}:{os.environ['PATH']}"}):
                helper.run_privileged(application(), argv, results.append, typed)
                wait_until(lambda: results)
        return results

    def test_success(self):
        self.assertEqual(self.run_with_fake_pkexec(["true"]), [None])

    def test_stderr_is_the_reason(self):
        self.assertEqual(
            self.run_with_fake_pkexec(["sh", "-c", "echo this device has no charge limit >&2; exit 1"]),
            ["this device has no charge limit"])

    def test_a_typed_text_is_the_helper_s_input(self):
        script = ["sh", "-c", 'read -r typed; echo "read $typed" >&2; cat >&2; exit 1']
        self.assertEqual(self.run_with_fake_pkexec(script, "linuxroot\n"), ["read linuxroot"])
        # Without one there is nothing to read, and nobody waits for it.
        self.assertEqual(self.run_with_fake_pkexec(script), ["read"])

    def test_missing_pkexec(self):
        application()
        results = []
        with mock.patch.dict("os.environ", {"PATH": "/nonexistent"}):
            helper.run_privileged(application(), ["true"], results.append)
            wait_until(lambda: results)
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0])


class Window(unittest.TestCase):
    """Main.qml with the real bridges on the fake tablet.
    COMPANION_KDE_SCREENSHOTS=<dir> also saves a picture of each page."""

    COVER = dict(keyboard_present=True, keyboard_model="EF-DX825",
                 keyboard_name="Galaxy Tab S10+ | S9+ Book Cover Keyboard (AI Key)")

    @classmethod
    def setUpClass(cls):
        # One window for the class: the bridges are registered with QML once.
        app = application()
        cls.messages = []

        def handler(kind, _context, message):
            library = PAGE_ROW_WARNING in message or message in ABOUT_PAGE_WARNINGS
            if kind != QtMsgType.QtDebugMsg and not library:
                cls.messages.append(f"{kind.name}: {message}")

        cls.tablet = FakeTablet()
        cls.tablet.__enter__()
        cls.addClassCleanup(cls.tablet.__exit__, None, None, None)
        settings = cls.settings = cls.tablet.settings
        cls.client = FakeHardwareClient()
        cls.boot = FakeBoot()
        with mock.patch.object(hardware_service, "START_MS", 0):
            hardware = HardwareService(app, client=cls.client)
        cls.app_bridge = AppBridge(app)
        cls.battery = BatteryBridge(app, privileged=cls.tablet.privileged)
        cls.background_apps = BackgroundAppsBridge(app, present=lambda: {"steam", "firefox"},
                                                   details=details)
        cls.speakers = SpeakerProtectionBridge(app)
        cls.developer = DeveloperBridge(app, privileged=cls.tablet.privileged)
        cls.dualboot = DualbootBridge(app, boot=cls.boot, privileged=cls.tablet.privileged)
        cls.encryption_side = FakeEncryption()
        cls.encryption = EncryptionBridge(
            app, privileged=cls.encryption_side.privileged, read=cls.encryption_side.read,
            restart=cls.encryption_side.restart, read_check=cls.encryption_side.read_check)
        cls.fingerprint = FingerprintBridge(app, manager=FakeFingerprintManager)
        cls.sensors = SensorsBridge(app, stream=sensor_stream, light=FakeLight)
        cls.receiver = FakeReceiver()
        cls.assist = FakeAssist()
        cls.gps = GpsBridge(app, receiver=cls.receiver, assist=cls.assist,
                            privileged=cls.tablet.privileged)
        cls.pen = PenBridge(hardware, settings, app)
        cls.brightness = FakeBrightness()
        cls.refresh = FakeRefresh()
        cls.still = FakeStill()
        cls.home = HomeBridge(cls.app_bridge.pages, app)
        cls.display = DisplayBridge(app, privileged=cls.tablet.privileged, colour=FakeColour(),
                                    brightness=cls.brightness, refresh=cls.refresh,
                                    still=cls.still)
        main.register({
            "App": cls.app_bridge,
            "Preferences": SettingsBridge(settings, app),
            "Hardware": hardware,
            "Actions": ActionsBridge(settings, app, applications=lambda: [
                {"id": "org.kde.dolphin.desktop", "name": "Dolphin",
                 "icon": "system-file-manager"},
                {"id": "org.kde.konsole.desktop", "name": "Konsole",
                 "icon": "utilities-terminal"}]),
            "Home": cls.home,
            "Pen": cls.pen,
            "CoverKeyboard": KeyboardBridge(hardware, settings, app),
            "Sound": SoundBridge(app, applier=lambda gains: True),
            "SpeakerProtection": cls.speakers,
            "Display": cls.display,
            # Without this the bridge would talk to a session service that is
            # really running, and light the torch of the tablet the tests run on.
            "System": SystemBridge(app, privileged=cls.tablet.privileged,
                                   api=FakeTorchService(False)),
            "Dualboot": cls.dualboot,
            "Fingerprint": cls.fingerprint,
            "Encryption": cls.encryption,
            "Battery": cls.battery,
            "BackgroundApps": cls.background_apps,
            "Sensors": cls.sensors,
            "Gps": cls.gps,
            "Developer": cls.developer,
        })
        cls.addClassCleanup(qInstallMessageHandler, qInstallMessageHandler(handler))
        cls.engine = QQmlApplicationEngine()
        cls.engine.load(QUrl.fromLocalFile(str(QML / "Main.qml")))
        assert len(cls.engine.rootObjects()) == 1, cls.messages
        cls.window = cls.engine.rootObjects()[0]
        cls.pen.watch(cls.window)
        cls.addClassCleanup(cls.close)

    @classmethod
    def close(cls):
        for polled in (cls.battery, cls.speakers, cls.developer, cls.sensors, cls.gps, cls.pen,
                       cls.encryption, cls.background_apps, cls.home):
            polled.active = False
        cls.window.close()
        settle()
        del cls.engine

    def setUp(self):
        self.window.setWidth(1400)
        # Tall enough for every row of the longest page to be tapped.
        self.window.setHeight(2600)
        self.window.showPage("home")
        self.messages.clear()
        self.tablet.helper_runs.clear()
        self.tablet.helper_failure = None
        self.boot.calls.clear()
        self.encryption_side.__init__()
        self.dualboot._set_busy(False)
        if self.fingerprint._manager.running:
            self.fingerprint._manager.finish("cancelled")
        self.client.change(**DOCKED, **self.COVER)

    def show(self, name, prints=("left-thumb",)):
        self.window.showPage(name)
        if name == "battery":
            wait_for(self.battery.readingsChanged)
        if name == "sound":
            wait_for(self.speakers.reportChanged)
        if name == "developer":
            wait_for(self.developer.stateChanged)
        if name == "encryption":
            wait_until(lambda: self.encryption.state["loaded"] or self.encryption.state["error"])
        if name == "fingerprint":
            manager = self.fingerprint._manager
            if prints is None:
                manager.finish("failed", "NoSuchDevice")
            else:
                manager.event(event="prints", prints=list(prints))
                manager.finish("listed")
        pause(300)

    def items(self):
        def below(item):
            for child in item.childItems():
                yield child
                yield from below(child)

        return [item for item in below(self.window.contentItem()) if item.isVisible()]

    def control(self, text, kind="checked"):
        """The visible control labelled `text`: the one with a `kind` property."""
        label = "placeholderText" if kind == "placeholderText" else "text"
        found = [item for item in self.items()
                 if item.property(label) == text and item.property(kind) is not None]
        self.assertEqual(len(found), 1, text)
        return found[0]

    def shown(self, text):
        """Whether a visible label, row or message says `text`."""
        return any(text in (item.property("text"), item.property("title"))
                   for item in self.items())

    def tap(self, item):
        centre = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         centre)
        pause(400)  # a dialog opens or closes

    def assert_no_messages(self):
        self.assertEqual(self.messages, [], "\n".join(self.messages))

    def test_every_page_loads_without_warnings(self):
        shots = os.environ.get("COMPANION_KDE_SCREENSHOTS")
        # The tablet's screen at 200 %, both ways up, and a narrow split; the
        # last without the session service and without a fingerprint reader.
        for width, height, service in ((1400, 876, True), (876, 1400, True), (420, 760, False)):
            self.window.setWidth(width)
            self.window.setHeight(height)
            if not service:
                self.client.change(**{name: getattr(HardwareState(), name)
                                      for name in (*DOCKED, *self.COVER)})
                self.client.stop()
            for page in self.app_bridge.pages:
                self.show(page["name"], prints=("left-thumb",) if service else None)
                self.assertEqual(self.window.property("currentPage"), page["name"])
                if shots:
                    self.window.grabWindow().save(str(Path(shots) / f"{width}-{page['name']}.png"))
            self.window.showAbout()
            pause(300)
            if shots:
                self.window.grabWindow().save(str(Path(shots) / f"{width}-about.png"))
        self.assert_no_messages()

    def test_the_gps_page_runs_the_receiver_and_shows_the_satellites(self):
        self.receiver.calls.clear()
        self.show("gps")
        self.assertEqual(self.receiver.calls, ["start"])
        self.receiver.changed({
            "State": "fixed", "SatellitesUsed": 2, "SatellitesTracked": 3, "Satellites": GPS_SKY,
            "Position": (-12.345678, 5.5, 3.6, 51.2, 0.0, math.nan, 1798848000000)})
        pause(300)
        texts, items = set(), [self.window.contentItem()]
        while items:
            item = items.pop()
            texts.add(item.property("text"))
            if item.objectName() == "signalBar":
                self.assertGreater(item.width(), 100)
            items += item.childItems()
        self.assertLessEqual({"Position found", "GPS 14", "L1 C/A, L5", "44 dB-Hz", "G14"}, texts)
        self.assert_no_messages()
        if directory := os.environ.get("COMPANION_KDE_SCREENSHOTS"):
            self.window.grabWindow().save(f"{directory}/gps-found.png")
        self.window.showPage("home")
        settle()
        self.assertEqual(self.receiver.calls, ["start", "stop"])

    def test_choosing_where_gps_gets_its_satellite_data(self):
        self.show("gps")
        self.assertTrue(self.control("GrapheneOS").property("checked"))
        self.assertFalse(self.shown("Your own server"))
        self.tap(self.control("Qualcomm"))
        self.assertEqual(self.tablet.helper_runs, [["gts9p-gnss-assist", "set", "qualcomm"]])
        # The helper here saves nothing: the page goes back to what is in effect.
        self.assertTrue(wait_until(lambda: not self.gps.assist["busy"]))
        pause(100)
        self.assertTrue(self.control("GrapheneOS").property("checked"))
        self.assertFalse(self.control("Qualcomm").property("checked"))
        self.assist.saved = "https://example.org/orbits.bin"
        self.addCleanup(setattr, self.assist, "saved", "grapheneos")
        self.gps._show()
        pause(100)
        self.assertTrue(self.control("Your own server").property("checked"))
        self.assertFalse(self.control("GrapheneOS").property("checked"))
        self.assert_no_messages()

    def test_tapping_a_preset_saves_it(self):
        self.show("sound")
        self.tap(self.control("Bass boost"))
        self.assertEqual(json.loads(self.tablet.equalizer_file.read_text())["preset"],
                         "bass-boost")
        self.assertTrue(self.control("Bass boost").property("checked"))
        self.assertFalse(self.control("Balanced").property("checked"))
        self.assert_no_messages()

    def test_choosing_an_app_to_pause(self):
        self.show("background-apps")
        self.assertTrue(wait_until(lambda: len(self.background_apps.apps) == 2))
        pause(200)
        self.assertTrue(self.control("Steam").property("checked"))
        self.tap(self.control("Firefox"))
        self.assertEqual(app_freeze.load()["apps"], ["steam", "firefox"])
        self.assertTrue(self.control("Firefox").property("checked"))
        self.tap(self.control("Pause selected apps"))
        self.assertFalse(app_freeze.load()["enabled"])
        self.assertFalse(self.control("Firefox").property("enabled"))
        self.assert_no_messages()

    def test_tapping_a_switch_runs_the_helper(self):
        self.show("battery")
        self.tap(self.control("Limit charging"))
        self.assertEqual(self.tablet.helper_runs, [["charge-limit", "set", "on", "80"]])
        self.assertTrue(self.control("Limit charging").property("checked"))
        self.assertEqual(self.control("Charge up to", "currentIndex").property("currentIndex"), 6)

    def test_a_refused_change_puts_the_switch_back(self):
        self.show("battery")
        self.tablet.helper_failure = "not authorized"
        failures = []
        self.battery.changeFailed.connect(failures.append)
        self.assertTrue(self.control("Fast charging").property("checked"))
        self.tap(self.control("Fast charging"))
        self.assertEqual(self.tablet.helper_runs, [["charge-limit", "fast-charge", "off"]])
        self.assertEqual(failures, ["Couldn't change it: not authorized"])
        self.assertTrue(self.control("Fast charging").property("checked"))
        self.assert_no_messages()

    def test_the_vibration_switch_writes_the_setting(self):
        self.show("sound")
        self.assertTrue(self.control("Vibrate for notifications").property("checked"))
        self.tap(self.control("Vibrate for notifications"))
        self.assertFalse(self.settings.get_boolean("notification-haptics-enabled"))
        self.settings.reset("notification-haptics-enabled")
        self.assertTrue(self.control("Vibrate for notifications").property("checked"))
        self.assert_no_messages()

    def test_usb_debugging_asks_first(self):
        self.show("developer")
        self.tap(self.control("USB debugging"))
        self.assertTrue(self.shown("Allow USB debugging?"))
        self.tap(self.control("Cancel"))
        self.assertEqual(self.tablet.helper_runs, [])
        self.assertFalse(self.control("USB debugging").property("checked"))
        self.tap(self.control("USB debugging"))
        self.tap(self.control("OK"))
        self.assertEqual(self.tablet.helper_runs, [["adb", "set", "1", "0"]])
        self.assertTrue(wait_until(lambda: self.developer.state["usb"]))
        self.assertTrue(self.control("USB debugging").property("checked"))
        self.assertEqual(self.control("adb daemon", "value").property("value"), "Running")
        # Turning it off asks nothing.
        self.tap(self.control("USB debugging"))
        self.assertEqual(self.tablet.helper_runs[-1], ["adb", "set", "0", "0"])
        self.assertTrue(wait_until(lambda: not self.developer.state["usb"]))
        self.assert_no_messages()

    def test_sleep_is_only_on_the_developer_page_to_get_out_of_deep_sleep(self):
        self.show("developer")
        self.assertFalse(self.shown("Use standard sleep mode"))
        self.tablet.deep_flag.touch()
        self.developer.refresh()
        self.assertTrue(wait_until(lambda: self.developer.state["deepSleep"]))
        pause(200)
        self.tap(self.control("Use standard sleep mode", "description"))
        self.assertEqual(self.tablet.helper_runs, [["sleep-mode", "set", "light"]])
        self.assertTrue(wait_until(lambda: not self.developer.state["deepSleep"]))
        self.assert_no_messages()

    def test_home_leads_to_the_pages(self):
        self.assertTrue(wait_until(lambda: self.home.status["battery"]["value"]))
        pause(200)
        self.assertEqual(self.control("Battery", "value").property("value"), "76 %")
        self.assertEqual(self.control("Cover keyboard", "value").property("value"), "Connected")
        self.tap(self.control("Last sleep", "value"))
        self.assertEqual(self.window.property("currentPage"), "battery")
        self.assertFalse(self.home.active)
        self.assert_no_messages()

    def test_choosing_when_a_still_picture_goes_to_60_hz(self):
        self.show("display")
        self.assertTrue(self.control("Only when the screen is bright").property("checked"))
        self.tap(self.control("Always"))
        self.assertEqual(self.tablet.helper_runs, [["gts9p-still-rate", "set", "all"]])
        # The helper here saves nothing: the page goes back to what is in effect.
        self.assertTrue(wait_until(lambda: not self.display.stillRate["busy"]))
        pause(100)
        self.assertTrue(self.control("Only when the screen is bright").property("checked"))
        self.assertFalse(self.control("Always").property("checked"))
        self.assert_no_messages()

    def test_choosing_an_action_for_a_button(self):
        self.show("system")
        self.tap(self.control("Volume up: press and hold"))
        self.assertTrue(self.shown("Action for Volume up: press and hold"))
        self.tap(self.control("Take a screenshot"))
        self.assertEqual(self.settings.get_string("button-volume-up-hold"), "screenshot")
        self.assertTrue(self.shown("Take a screenshot"))
        self.settings.reset("button-volume-up-hold")
        self.assert_no_messages()

    def test_choosing_a_key_to_simulate(self):
        self.show("system")
        self.tap(self.control("Power: double press"))
        self.tap(self.control("Simulate a key"))
        self.assertTrue(self.shown("No key selected"))
        self.assertFalse(self.control("Save").property("enabled"))
        self.tap(self.control("Ctrl"))
        self.tap(self.control("A"))
        self.assertTrue(self.shown("Ctrl + A"))
        self.tap(self.control("Save"))
        self.assertEqual(self.settings.get_string("button-power-double"), "key")
        self.assertEqual(targets(self.settings), {"button-power-double": "29+30"})
        self.assertTrue(self.shown("Ctrl + A"))
        self.settings.reset("button-power-double")
        self.settings.reset("action-targets")
        self.assert_no_messages()

    def test_choosing_an_application(self):
        self.show("keyboard")
        self.tap(self.control("Fn + F1"))
        self.tap(self.control("Open an application"))
        self.tap(self.control("Konsole"))
        self.assertEqual(self.settings.get_string("key-fn-f1"), "app")
        self.assertEqual(targets(self.settings), {"key-fn-f1": "org.kde.konsole.desktop"})
        # An application's file is not offered as the command to run.
        self.tap(self.control("Fn + F1"))
        self.tap(self.control("Run a command"))
        self.assertEqual(self.control("Command to execute", "placeholderText").property("text"), "")
        self.assertFalse(self.control("Save").property("enabled"))
        self.tap(self.control("Cancel"))
        self.assertEqual(self.settings.get_string("key-fn-f1"), "app")
        self.settings.reset("key-fn-f1")
        self.settings.reset("action-targets")
        self.assert_no_messages()

    def test_forgetting_the_learned_brightness(self):
        self.brightness.factor = 1.5
        self.show("display")
        self.assertTrue(self.shown("Your preference: 50 % brighter than standard."))
        self.tap(self.control("Reset learned brightness"))
        self.assertEqual(self.brightness.factor, 1.0)
        self.assertTrue(self.shown("No changes learned yet."))
        self.assertFalse(self.control("Reset learned brightness").property("enabled"))
        self.assert_no_messages()

    def test_the_power_saving_refresh_rate_is_a_switch(self):
        self.show("display")
        self.tap(self.control("Always use 60 Hz"))
        self.assertTrue(self.refresh.on)
        self.assertTrue(self.display.savingRefresh)
        self.tap(self.control("Always use 60 Hz"))
        self.assertFalse(self.refresh.on)
        self.assert_no_messages()

    def test_double_tap_to_wake_is_with_the_touchscreen(self):
        self.show("display")
        self.assertTrue(self.shown("Increased touch sensitivity"))
        self.tap(self.control("Double tap to wake"))
        self.assertEqual(self.tablet.helper_runs[-1], ["charge-limit", "double-tap", "on"])
        self.assertTrue(wait_until(lambda: self.battery.settings["doubleTap"]))
        self.show("battery")
        self.assertFalse(self.shown("Double tap to wake"))
        self.show("display")
        self.tap(self.control("Double tap to wake"))
        self.assertTrue(wait_until(lambda: not self.battery.settings["doubleTap"]))
        self.assert_no_messages()

    def test_the_torch_switch_lights_the_led(self):
        self.show("system")
        self.tap(self.control("Flashlight"))
        self.assertEqual(self.tablet.led_brightness, 128)
        self.tap(self.control("Flashlight"))
        self.assertEqual(self.tablet.led_brightness, 0)
        self.assert_no_messages()

    def test_restart_now_starts_the_switch(self):
        self.show("dualboot")
        self.assertTrue(self.shown("Arch Linux") and self.shown("One UI"))
        self.tap(self.control("Restart now"))
        self.assertTrue(self.shown("Restart into One UI?"))
        self.assertEqual(self.boot.calls, [("status",)])
        self.tap(self.control("Switch and restart"))
        self.assertEqual(self.boot.calls, [("status",), ("switch", "android", True)])
        self.assertFalse(self.control("Restart now").property("enabled"))
        self.assertTrue(self.shown("The boot partitions are written."))
        self.assert_no_messages()

    def test_a_cancelled_switch_writes_nothing(self):
        self.show("dualboot")
        for button, question in (("Restart now", "Restart into One UI?"),
                                 ("On next restart", "Use One UI after the next restart?")):
            self.tap(self.control(button))
            self.assertTrue(self.shown(question))
            self.tap(self.control("Cancel"))
            self.assertFalse(self.shown(question))
        self.assertEqual(self.boot.calls, [("status",)])
        self.assertTrue(self.control("Restart now").property("enabled"))
        self.assert_no_messages()

    def test_on_next_restart_asks_first(self):
        self.show("dualboot")
        self.tap(self.control("On next restart"))
        self.tap(self.control("Confirm"))
        self.assertEqual(self.boot.calls[:2], [("status",), ("switch", "android", False)])
        self.assert_no_messages()

    def test_a_special_restart_asks_first(self):
        self.show("dualboot")
        restart = [item for item in self.items()
                   if item.property("text") == "Restart" and item.property("checked") is not None]
        self.assertEqual(len(restart), 2)  # recovery, Download mode
        self.tap(restart[1])
        self.assertTrue(self.shown("Restart into Download mode?"))
        self.tap(self.control("Cancel"))
        self.assertEqual(self.boot.calls, [("status",)])
        self.tap(restart[0])
        self.assertTrue(self.shown("Restart into Recovery?"))
        self.tap(self.control("Restart tablet"))
        self.assertEqual(self.boot.calls, [("status",), ("reboot", "recovery")])

    # Encryption: the states and what each tap leads to.  Pictures of the
    # states go where those of the pages go.
    def show_encryption(self, picture="", **values):
        self.encryption_side.values.update(values)
        self.window.showPage("home")
        self.encryption._state = {**self.encryption._state, "loaded": False, "error": ""}
        self.show("encryption")
        self.picture(picture)

    def picture(self, name):
        shots = os.environ.get("COMPANION_KDE_SCREENSHOTS")
        if shots and name:
            self.window.grabWindow().save(str(Path(shots) / f"encryption-{name}.png"))

    def says(self, text):
        return any(text in str(item.property(name) or "") for item in self.items()
                   for name in ("text", "title", "subtitle", "description", "value"))

    def test_encryption_with_everything_in_place(self):
        self.show_encryption("everything")
        self.assertEqual(self.control("Boot PIN", "value").property("value"), "Set")
        self.assertEqual(self.control("Recovery key", "value").property("value"), "Set up")
        self.assertFalse(self.says("No recovery key is set up"))
        self.assertFalse(self.shown("Turn on encryption"))
        self.assertFalse(self.shown("Restart now"))
        for command in ("sudo gts9p-encryption pin-off",
                        "sudo gts9p-encryption header-backup FILE",
                        "sudo systemd-cryptenroll --recovery-key /dev/disk/by-partlabel/linuxroot"):
            self.assertTrue(self.control(command, "readOnly").property("readOnly"), command)
        self.assertFalse(self.shown("sudo gts9p-encryption engine"))
        self.assertEqual(self.encryption_side.requests, [])
        self.assert_no_messages()

    def test_changing_the_boot_pin_leaves_a_request_and_offers_the_restart(self):
        self.show_encryption()
        self.tap(self.control("Change boot PIN"))
        self.assertTrue(self.shown("Change boot PIN?"))
        self.picture("pin-question")
        self.tap(self.control("Cancel"))
        self.assertEqual(self.encryption_side.requests, [])
        self.tap(self.control("Change boot PIN"))
        self.tap(self.control("Schedule for next restart"))
        self.assertEqual([request[1:] for request in self.encryption_side.requests],
                         [("request-pin", None)])
        self.assertTrue(wait_until(lambda: self.encryption.state["pinAsked"]))
        self.assertTrue(self.shown("Restart now?"))
        pause(400)
        self.picture("restart-question")
        self.tap(self.control("Later"))
        self.assertEqual(self.encryption_side.restarts, 0)
        # Still offered, and the request can be taken back.
        self.assertFalse(self.control("Change boot PIN").property("enabled"))
        self.picture("pin-asked")
        self.tap(self.control("Restart now"))
        self.assertEqual(self.encryption_side.restarts, 1)
        self.tap(self.control("Cancel request"))
        self.assertEqual(self.encryption_side.requests[-1][1:], ("cancel", None))
        self.assertTrue(wait_until(lambda: not self.encryption.state["pinAsked"]))
        pause(300)
        self.assertFalse(self.shown("Cancel request"))
        self.assertTrue(self.control("Change boot PIN").property("enabled"))
        self.assert_no_messages()

    def test_restarting_from_the_question(self):
        self.show_encryption(boot_pin="no")
        self.tap(self.control("Set up boot PIN"))
        self.tap(self.control("Schedule for next restart"))
        self.assertTrue(wait_until(lambda: self.shown("Restart now?")))
        pause(300)
        # The question's own button, not the one of the message on the page.
        self.tap([item for item in self.items() if item.property("text") == "Restart now"
                  and item.property("checked") is not None][-1])
        self.assertEqual(self.encryption_side.restarts, 1)
        self.assertFalse(self.shown("Restart now?"))
        self.assert_no_messages()

    def test_without_a_recovery_key_no_pin_is_offered(self):
        self.show_encryption("no-recovery-key", recovery_key="no", boot_pin="no",
                             header_copy="none", opened="dm-crypt", sector_size="4096")
        self.assertTrue(self.says("No recovery key is set up. If you forget"))
        self.assertFalse(self.control("Set up boot PIN").property("enabled"))
        self.tap(self.control("Set up boot PIN"))
        self.assertEqual(self.encryption_side.requests, [])
        self.assertTrue(self.shown("sudo gts9p-encryption engine"))
        self.assert_no_messages()

    def test_encrypting_wants_the_partition_s_name_typed(self):
        self.show_encryption("plain", **FakeEncryption.PLAIN)
        self.assertFalse(self.shown("Boot PIN"))
        self.tap(self.control("Turn on encryption"))
        self.assertTrue(self.shown("Turn on device encryption?"))
        field = self.control("Partition name", "placeholderText")
        self.assertEqual(field.property("text"), "")
        yes = "Encrypt at next restart"
        for wrong in ("", "linux", "LINUXROOT", "linuxroot "):
            field.setProperty("text", wrong)
            self.assertFalse(self.control(yes).property("enabled"), wrong)
        self.tap(self.control(yes))
        self.assertEqual(self.encryption_side.requests, [])
        field.setProperty("text", "linuxroot")
        self.picture("encrypt-question")
        self.tap(self.control(yes))
        self.assertEqual([request[1:] for request in self.encryption_side.requests],
                         [("request-encrypt", "linuxroot\n")])
        self.assertTrue(wait_until(lambda: self.encryption.state["encryptAsked"]))
        pause(400)
        self.tap(self.control("Later"))
        self.picture("encrypt-asked")
        self.assertFalse(self.shown("Turn on device encryption?"))
        self.assert_no_messages()

    def test_a_pin_that_was_not_set_is_said(self):
        self.show_encryption("pin-failed", header_copy="outdated", pin_result=(
            "not set: the secure element did not take it (status 1); the PIN from before is gone too"),
            boot_pin="no")
        self.assertTrue(self.says("The boot PIN wasn't changed: the secure element did not take it"))
        self.assertTrue(self.says("Out of date: keys have changed since"))
        self.assert_no_messages()

    def test_a_storage_without_encryption_is_warned_about(self):
        self.show_encryption(**FakeEncryption.PLAIN)
        self.assertTrue(self.says("Your data isn't encrypted."))
        for gone in ("Automatic switch-off", "Startup check"):
            self.assertFalse(self.shown(gone), gone)
        switch = self.control("Remind me at login")
        self.assertTrue(switch.property("checked"))
        self.tap(switch)
        self.assertFalse(boot_check.reminder())
        self.assertFalse(self.control("Remind me at login").property("checked"))
        self.assertTrue(self.says("Your data isn't encrypted."))  # here it stays
        self.tap(self.control("Remind me at login"))
        self.assertTrue(boot_check.reminder())
        self.encryption_side.__init__()
        self.show_encryption()
        self.assertFalse(self.says("Your data isn't encrypted."))
        self.assertEqual(self.encryption_side.requests, [])
        self.assert_no_messages()

    def test_choosing_when_it_switches_off(self):
        self.show_encryption(switch_off="8")
        box = self.control("Switch off when locked", "currentIndex")
        self.assertEqual(box.property("currentIndex"), 2)
        self.assertFalse(self.says("The saved setting can't be read"))
        self.encryption_side.refusal = "gts9p-encryption: the setting could not be written"
        box.setProperty("currentIndex", 4)
        self.encryption.setSwitchOff(4)
        self.assertTrue(wait_until(lambda: not self.encryption.busy))
        settle()
        self.assertEqual(box.property("currentIndex"), 2)
        self.encryption_side.refusal = None
        self.encryption.setSwitchOff(4)
        self.assertTrue(wait_until(lambda: self.encryption.state["switchOffIndex"] == 4))
        self.assertEqual(box.property("currentIndex"), 4)
        self.assertFalse(self.shown("Restart now?"))
        self.assertEqual([request[1:] for request in self.encryption_side.requests],
                         [("switch-off-24", None)] * 2)
        self.show_encryption("switch-off-damaged", switch_off="damaged")
        self.assertTrue(self.says("The saved setting can't be read"))
        self.assert_no_messages()

    def test_changes_found_at_the_start(self):
        self.encryption_side.found()
        self.show_encryption("check-ok")
        self.assertEqual(self.control("Result", "value").property("value"), "No changes found")
        self.assertFalse(self.says("The tablet has been changed"))
        self.assertFalse(self.shown("I made this change"))
        self.encryption_side.found(result="changed", recovery="changed", header="changed")
        self.show_encryption("check-changed")
        self.assertTrue(self.says("The tablet has been changed: recovery system, encryption keys."))
        self.tap(self.control("I made this change"))
        self.assertTrue(self.shown("Did you make this change?"))
        self.picture("check-question")
        self.tap(self.control("Cancel"))
        self.assertEqual(self.encryption_side.requests, [])
        self.tap(self.control("I made this change"))
        self.tap(self.control("Confirm"))
        self.assertEqual([request[1:] for request in self.encryption_side.requests],
                         [("accept-changes", None)])
        self.assertTrue(wait_until(lambda: not self.encryption.bootCheck["changed"]))
        pause(300)
        self.assertFalse(self.says("The tablet has been changed"))
        self.assertFalse(self.shown("Restart now?"))
        # Other startup software than the package's is not to be confirmed.
        self.encryption_side.found(result="changed", boot="changed")
        self.show_encryption("check-software")
        self.assertTrue(self.says("The startup software isn't the installed version"))
        self.assertFalse(self.shown("I made this change"))
        self.assert_no_messages()

    def test_encryption_that_cannot_be_read_says_why(self):
        self.encryption_side.unreadable = "not authorized"
        self.show_encryption("unreadable")
        self.assertTrue(self.says("read the encryption status: not authorized"))
        for gone in ("Status", "Boot PIN", "Device encryption", "Advanced"):
            self.assertFalse(self.shown(gone), gone)
        self.assert_no_messages()

    def test_copying_a_command(self):
        self.show_encryption(boot_pin="no")
        # In the clipboard of the platform without a screen, nobody's own.
        self.assertEqual(QApplication.platformName(), "offscreen")
        copies = [item for item in self.items() if item.property("text") == "Copy the command"
                  and item.property("checked") is not None]
        self.tap(copies[-1])
        self.assertEqual(QApplication.clipboard().text(), "sudo gts9p-encryption header-backup FILE")
        self.assert_no_messages()

    def test_the_only_field_of_the_encryption_page_is_the_partition_s_name(self):
        """No place to type a PIN, a passphrase or a recovery key, dialogs
        included."""
        def editable(parent):
            for item in parent.childItems():
                # A list to choose from draws its text with a field of its
                # style's, which is off unless the list is editable.
                if parent.property("editable") is False and not item.property("enabled"):
                    continue
                if item.property("cursorPosition") is not None and not item.property("readOnly"):
                    yield item.property("placeholderText")
                yield from editable(item)

        for values in ({}, {"boot_pin": "no"}):
            self.show_encryption(**values)
            self.assertEqual(list(editable(self.window.contentItem())), [])
            self.tap(self.control("Change boot PIN" if not values else "Set up boot PIN"))
            self.assertEqual(list(editable(self.window.contentItem())), [])
            self.tap(self.control("Cancel"))
        self.show_encryption(**FakeEncryption.PLAIN)
        self.tap(self.control("Turn on encryption"))
        self.assertEqual(list(editable(self.window.contentItem())), ["Partition name"])
        self.tap(self.control("Cancel"))

    def test_erasing_asks_first(self):
        self.show("dualboot")
        self.tap(self.control("Erase…"))
        self.assertTrue(self.shown("Erase all data?"))
        self.tap(self.control("Cancel"))
        self.assertEqual(self.tablet.helper_runs, [])
        self.tap(self.control("Erase…"))
        self.tap(self.control("Erase and restart"))
        self.assertEqual(self.tablet.helper_runs, [["factory-reset", "schedule"]])
        self.assert_no_messages()

    def test_without_a_reader_the_page_says_so(self):
        self.show("fingerprint", prints=None)
        self.assertTrue(self.shown("No fingerprint reader was found."))
        for gone in ("Saved fingerprints", "Fingerprint 4", "Test fingerprints", "Reader", "Ready"):
            self.assertFalse(self.shown(gone), gone)
        self.assert_no_messages()

    def test_deleting_a_fingerprint_asks_first(self):
        self.show("fingerprint")
        self.assertTrue(self.shown("Fingerprint 4"))
        self.tap(self.control("Delete Fingerprint 4"))
        self.assertTrue(self.shown("Delete Fingerprint 4?"))
        self.tap(self.control("Cancel"))
        self.assertEqual(self.fingerprint._manager.started[-1], ("list", None))
        self.tap(self.control("Delete Fingerprint 4"))
        self.tap(self.control("Delete"))
        self.assertEqual(self.fingerprint._manager.started[-1], ("delete", "left-thumb"))
        self.assert_no_messages()

    def test_enrolling_shows_only_the_reader(self):
        self.show("fingerprint")
        # No question which finger: the lowest free number.
        self.tap(self.control("Add fingerprint"))
        manager = self.fingerprint._manager
        self.assertEqual(manager.started[-1], ("enroll", "right-index-finger"))
        manager.event(event="ready", stages=18)
        pause(100)
        self.assertTrue(self.shown("Registering Fingerprint 1"))
        self.assertFalse(self.shown("Test fingerprints"))
        self.tap(self.control("Cancel"))
        self.assertEqual(manager.stopped, 1)
        self.assert_no_messages()

    def test_naming_a_fingerprint(self):
        self.show("fingerprint")
        self.addCleanup(self.fingerprint.rename, "left-thumb", "")
        self.tap(self.control("Name"))
        field = self.control("Fingerprint 4", "placeholderText")
        self.assertEqual(field.property("text"), "")
        field.setProperty("text", "Left thumb")
        self.tap(self.control("Cancel"))
        self.assertTrue(self.shown("Fingerprint 4"))
        self.tap(self.control("Name"))
        self.control("Fingerprint 4", "placeholderText").setProperty("text", "Left thumb")
        self.tap(self.control("Save"))
        self.assertTrue(self.shown("Left thumb"))
        self.assertFalse(self.shown("Fingerprint 4"))
        self.assertEqual(self.control("Delete Left thumb").property("text"), "Delete Left thumb")
        # The field starts from the name; emptied, the number is back.
        self.tap(self.control("Name"))
        field = self.control("Fingerprint 4", "placeholderText")
        self.assertEqual(field.property("text"), "Left thumb")
        field.setProperty("text", "")
        self.tap(self.control("Save"))
        self.assertTrue(self.shown("Fingerprint 4"))
        self.assert_no_messages()

    def test_the_pen_draws_in_its_box(self):
        self.show("pen")
        box = next(item for item in self.items() if item.property("strokes") is not None)
        inside = box.mapToScene(QPointF(60, 40))
        pen = QPointingDevice(
            "test pen", 7, QPointingDevice.DeviceType.Stylus, QPointingDevice.PointerType.Pen,
            QPointingDevice.Capability.Pressure, 1, 2)
        self.addCleanup(pen.deleteLater)

        tip, side = Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton

        def send(kind, x, pressure, button, buttons):
            position = QPointF(inside.x() + x, inside.y())
            QApplication.sendEvent(self.window, QTabletEvent(
                kind, pen, position, position, pressure, 10.0, 5.0, 0.0, 0.0, 0.0,
                Qt.KeyboardModifier.NoModifier, button, buttons))

        # The side button in the air is a press and a release too, and draws
        # nothing.
        send(QEvent.Type.TabletPress, 0, 0.0, side, side)
        send(QEvent.Type.TabletMove, 10, 0.0, Qt.MouseButton.NoButton, side)
        send(QEvent.Type.TabletRelease, 10, 0.0, side, Qt.MouseButton.NoButton)
        pause(100)
        self.assertEqual(box.property("strokes").toVariant(), [])
        # Letting go of the side button does not end the line.
        send(QEvent.Type.TabletPress, 0, 0.4, tip, tip | side)
        send(QEvent.Type.TabletRelease, 0, 0.4, side, tip)
        send(QEvent.Type.TabletMove, 30, 0.8, Qt.MouseButton.NoButton, tip)
        send(QEvent.Type.TabletRelease, 30, 0.0, tip, Qt.MouseButton.NoButton)
        pause(100)
        strokes = box.property("strokes").toVariant()
        self.assertEqual(strokes, [[[60.0, 40.0, 0.4], [60.0, 40.0, 0.4], [90.0, 40.0, 0.8]]])
        self.assertTrue(self.shown("Hovering · pressure 0 % · tilt 10°, 5° · button up"))
        self.assert_no_messages()

    def test_the_cover_s_page_follows_the_cover(self):
        self.show("keyboard")
        self.assertTrue(self.shown("EF-DX825 · Connected"))
        self.assertTrue(self.shown("Galaxy AI"))
        self.client.change(keyboard_present=False, keyboard_model="", keyboard_name="")
        pause(100)
        self.assertTrue(self.shown("Connect a compatible keyboard cover to continue"))
        self.assertFalse(self.shown("Special keys"))
        self.assert_no_messages()


if __name__ == "__main__":
    unittest.main()
