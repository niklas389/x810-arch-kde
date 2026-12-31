# SPDX-License-Identifier: MIT
"""Background apps: the session service's decisions, and the page's bridge."""
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from tests.fake_tablet import FakeTablet, application, wait_until

from galaxy_companion_kde import app_freeze, background_apps_bridge
from galaxy_companion_kde.app_freeze import Freezer, Manager, Sample
from galaxy_companion_kde.background_apps_bridge import BackgroundAppsBridge

STEAM, FIREFOX = "app-steam@1f.service", "app-firefox@2e.service"


class Names(unittest.TestCase):
    def test_units_of_the_ways_an_app_is_started(self):
        for unit, app in ((STEAM, "steam"), ("app-org.kde.kate-4711.scope", "org.kde.kate"),
                          ("app-flatpak-org.gimp.GIMP-815.scope", "org.gimp.GIMP"),
                          ("app-org.kde.kate@autostart.service", "org.kde.kate"),
                          (r"app-google\x2dchrome@3c.service", "google-chrome")):
            self.assertIn(app, app_freeze.app_ids(unit), unit)

    def test_nothing_else_is_an_app(self):
        for unit in ("plasma-kwin_wayland.service", "app-steam.slice", "app.slice", "app-", ""):
            self.assertEqual(app_freeze.app_ids(unit), [], unit)


class Choice(unittest.TestCase):
    def test_default_kept_and_damaged(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root, "new/frozen-apps.json")
            self.assertEqual(app_freeze.load(path), {"enabled": True, "apps": ["steam"]})
            app_freeze.save({"enabled": False, "apps": []}, path)
            self.assertEqual(app_freeze.load(path), {"enabled": False, "apps": []})
            for text in ("", "{", "[]", '{"enabled": true}', '{"enabled": true, "apps": [1]}'):
                path.write_text(text)
                self.assertEqual(app_freeze.load(path), app_freeze.DEFAULT, text)
        app_freeze.load(path)["apps"].append("x")
        self.assertEqual(app_freeze.DEFAULT["apps"], ["steam"])


class Seen(unittest.TestCase):
    def test_what_ran_is_kept(self):
        with tempfile.TemporaryDirectory() as root:
            path, known = Path(root, "new/seen.json"), {"steam", "firefox"}.__contains__
            self.assertEqual(app_freeze.seen(path), set())
            app_freeze.remember([STEAM, "app-agent@1.service", "plasma-x.service"], path, known)
            self.assertEqual(app_freeze.seen(path), {"steam"})
            app_freeze.remember([FIREFOX], path, known)
            app_freeze.remember([], path, known)
            self.assertEqual(app_freeze.seen(path), {"steam", "firefox"})
            self.assertEqual([file.name for file in path.parent.iterdir()], ["seen.json"])
            for text in ("", "{}", "3", "[1, 2]"):
                path.write_text(text)
                self.assertEqual(app_freeze.seen(path), set(), text)

    def test_nowhere_to_write_is_no_failure(self):
        with tempfile.NamedTemporaryFile() as file:
            app_freeze.remember([STEAM], Path(file.name, "seen.json"), lambda _app: True)


class SystemdManager(unittest.TestCase):
    SHOWN = "\n\n".join((
        f"Id={STEAM}\nControlGroup=/a/steam\nFreezerState=running\nCanFreeze=yes\nActiveState=active",
        f"Id={FIREFOX}\nControlGroup=/a/ff\nFreezerState=frozen\nCanFreeze=yes\nActiveState=active",
        "Id=app-a@1.service\nControlGroup=/a/a\nFreezerState=frozen-by-parent\nCanFreeze=yes\nActiveState=active",
        "Id=app-b@1.service\nControlGroup=\nFreezerState=running\nCanFreeze=yes\nActiveState=inactive",
        "Id=app-c@1.service\nControlGroup=/a/c\nFreezerState=running\nCanFreeze=no\nActiveState=active"))

    def test_units(self):
        run = lambda *_a, **_k: SimpleNamespace(returncode=0, stdout=self.SHOWN)
        self.assertEqual(Manager(run).units(), {
            STEAM: {"cgroup": "/a/steam", "frozen": False},
            FIREFOX: {"cgroup": "/a/ff", "frozen": True},
            # Frozen with everything else for a sleep: not this service's doing.
            "app-a@1.service": {"cgroup": "/a/a", "frozen": False}})

    def test_a_manager_that_does_not_answer(self):
        def run(*_a, **_k):
            raise OSError
        self.assertEqual(Manager(run).units(), {})
        self.assertFalse(Manager(run).freeze(STEAM))


class Activity(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        (self.root / "cg/steam/inner").mkdir(parents=True)
        (self.root / "cg/steam/inner/cgroup.procs").write_text("12\n")
        (self.root / "cg/steam/cgroup.procs").write_text("11\n")
        self.now = 0
        self.use()

    def use(self, cpu=0, written=0, command=b"steam\0"):
        (self.root / "cg/steam/cpu.stat").write_text(f"usage_usec {int(cpu * 1e6)}\nuser_usec 1\n")
        for pid in ("11", "12"):
            (self.root / "proc" / pid).mkdir(parents=True, exist_ok=True)
            (self.root / "proc" / pid / "io").write_text(
                f"wchar: 5\nwrite_bytes: {written if pid == '12' else 0}\ncancelled_write_bytes: 0\n")
            (self.root / "proc" / pid / "cmdline").write_bytes(command)

    def sample(self, sockets=None):
        return Sample("/steam", sockets or {}, self.root / "cg", self.root / "proc", lambda: self.now)

    def busy(self, before=None, after=None, **use):
        first = self.sample(before)
        self.now += 10
        self.use(**use)
        return self.sample(after).busy(first)

    def test_steam_at_rest(self):
        self.assertEqual(self.busy(cpu=0.43, written=80_000), "")

    def test_each_kind_of_work(self):
        self.assertEqual(self.busy(cpu=2), "processor")
        self.assertEqual(self.busy(cpu=2, written=5_000_000), "writes files")
        self.assertEqual(self.busy(cpu=2, written=5_000_000, command=b"reaper\0SteamLaunch\0AppId=1\0"),
                         "a game runs")

    def test_network_of_this_app_only(self):
        mine = lambda count: {"a b": ({"12"}, count)}
        self.assertEqual(self.busy(mine(10_000_000), mine(10_300_000)), "network")
        self.assertEqual(self.busy(mine(10_000_000), mine(10_001_000)), "")
        self.assertEqual(self.busy({}, {"a b": ({"99"}, 9_000_000)}), "")
        # One connection ended, another carries the download.
        self.assertEqual(self.busy({"old": ({"11"}, 90_000_000)}, mine(400_000)), "network")

    def test_sockets_of_ss(self):
        found = app_freeze.parse_sockets(
            'ESTAB 0 0 10.0.0.2:5 10.0.0.9:443 users:(("steam",pid=12,fd=5),("x",pid=13,fd=5)) '
            "cubic bytes_sent:100 bytes_acked:90 bytes_received:2000 segs_out:5\n"
            "ESTAB 0 0 10.0.0.2:6 10.0.0.9:22\n")
        self.assertEqual(found, {"10.0.0.2:5 10.0.0.9:443": ({"12", "13"}, 2100)})


class Sound(unittest.TestCase):
    def playing(self, *streams, recording=()):
        def run(command, **_k):
            chosen = streams if command[-1] == "sink-inputs" else recording
            return SimpleNamespace(returncode=0, stdout=json.dumps(list(chosen)))
        return app_freeze.playing(run)

    def test_streams(self):
        stream = lambda corked, **known: {"corked": corked, "properties": known}
        self.assertEqual(self.playing(), set())
        self.assertEqual(self.playing(stream(True)), set())
        self.assertEqual(self.playing(stream(False, **{"application.process.id": "12"})), {"12"})
        self.assertEqual(self.playing(recording=[stream(False, **{
            "application.process.id": "2", "pipewire.sec.pid": "812"})]), {"2", "812"})
        self.assertIsNone(self.playing(stream(False)))
        self.assertEqual(self.playing(stream(False, **{"node.virtual": "true"})), set())

    def test_no_answer_counts_as_sound(self):
        def run(*_a, **_k):
            raise OSError
        self.assertIsNone(app_freeze.playing(run))


class Screens(unittest.TestCase):
    def dark(self, **connectors):
        with tempfile.TemporaryDirectory() as root:
            Path(root, "card1").mkdir()
            for name, (status, dpms) in connectors.items():
                folder = Path(root, "card1-" + name)
                folder.mkdir()
                (folder / "status").write_text(status + "\n")
                (folder / "dpms").write_text(dpms + "\n")
            return app_freeze.screens_dark(root)

    def test_only_connected_screens_count(self):
        rest = {"DP": ("disconnected", "Off"), "Writeback": ("unknown", "On")}
        self.assertFalse(self.dark(DSI=("connected", "On"), **rest))
        self.assertTrue(self.dark(DSI=("connected", "Off"), **rest))

    def test_a_monitor_in_use(self):
        self.assertFalse(self.dark(DSI=("connected", "Off"), DP=("connected", "On")))

    def test_no_screen_is_not_dark(self):
        self.assertFalse(self.dark())


class FakeManager:
    def __init__(self):
        self.state = {STEAM: False, FIREFOX: False}
        self.calls = []

    def units(self):
        return {unit: {"cgroup": unit, "frozen": frozen} for unit, frozen in self.state.items()}

    def freeze(self, unit):
        self.calls.append(("freeze", unit))
        self.state[unit] = True
        return True

    def thaw(self, unit):
        self.calls.append(("thaw", unit))
        self.state[unit] = False
        return True


class Service(unittest.TestCase):
    """The whole loop against a clock of its own."""

    def setUp(self):
        self.now, self.lit, self.reasons = 0.0, [], {}
        self.sound = set()
        self.choice = {"enabled": True, "apps": ["steam"]}
        self.manager = FakeManager()
        self.noted = []
        test = self

        def dark():
            return not any(a <= test.now < b for a, b in test.lit)

        class FakeSample:
            def __init__(self, cgroup, _sockets):
                self.cgroup, self.pids = cgroup, {cgroup}

            def busy(self, _before):
                return test.reasons.get(self.cgroup, "")

        def sleep(seconds):
            test.now += max(seconds, 0.001)

        self.freezer = Freezer(dark, self.manager, lambda: self.choice, dict, lambda: self.sound,
                               FakeSample, sleep, lambda: self.now, lambda *_: None,
                               lambda units: self.noted.append(self.now))

    def run_until(self, end):
        while self.now < end:
            self.now += max(self.freezer.step(), 0.001)

    def test_frozen_after_the_grace_and_thawed_with_the_screen(self):
        self.lit = [(0, 100), (300, 400)]
        self.run_until(125)
        self.assertEqual(self.manager.calls, [])
        self.run_until(155)
        self.assertEqual(self.manager.calls, [("freeze", STEAM)])
        self.run_until(299)
        self.assertEqual(len(self.manager.calls), 1)
        self.run_until(301.1)
        self.assertEqual(self.manager.calls, [("freeze", STEAM), ("thaw", STEAM)])

    def test_running_apps_are_noted_only_while_the_screen_is_on(self):
        self.lit = [(0, 200)]
        self.run_until(600)
        self.assertEqual(len(self.noted), 4)
        self.assertLess(max(self.noted), 200)

    def test_a_short_dark_time_freezes_nothing(self):
        self.lit = [(0, 100), (135, 1000)]  # on again while the app is watched
        self.run_until(500)
        self.assertEqual(self.manager.calls, [])

    def test_a_download_is_waited_for(self):
        self.reasons = {STEAM: "network"}
        self.run_until(300)
        self.assertEqual(self.manager.calls, [])
        self.reasons = {}
        self.run_until(345)
        self.assertEqual(self.manager.calls, [("freeze", STEAM)])

    def test_sound(self):
        for sound in ({STEAM}, None):
            self.sound = sound
            self.run_until(self.now + 200)
            self.assertEqual(self.manager.calls, [], sound)

    def test_switched_off_or_not_chosen(self):
        self.choice = {"enabled": False, "apps": ["steam"]}
        self.run_until(200)
        self.choice = {"enabled": True, "apps": []}
        self.run_until(400)
        self.assertEqual(self.manager.calls, [])

    def test_several_apps_each_on_its_own(self):
        self.choice = {"enabled": True, "apps": ["steam", "firefox"]}
        self.reasons = {FIREFOX: "writes files"}
        self.run_until(200)
        self.assertEqual(self.manager.calls, [("freeze", STEAM)])
        self.reasons = {}
        self.run_until(300)
        self.assertEqual(self.manager.calls, [("freeze", STEAM), ("freeze", FIREFOX)])

    def test_the_end_of_the_service_thaws(self):
        def stop(_seconds):
            raise SystemExit
        self.run_until(100)
        self.freezer._sleep = stop
        self.freezer.recover = lambda: None
        with self.assertRaises(SystemExit):
            self.freezer.run()
        self.assertEqual(self.manager.state[STEAM], False)

    def test_what_a_dead_service_left_is_thawed(self):
        self.manager.state[FIREFOX] = True
        self.freezer.recover()
        self.assertEqual(self.manager.calls, [("thaw", FIREFOX)])


def details(app):
    return {"steam": {"id": "steam", "name": "Steam", "icon": "steam"},
            "firefox": {"id": "firefox", "name": "Firefox", "icon": "firefox"}}.get(app)


class Page(unittest.TestCase):
    def test_rows(self):
        rows = background_apps_bridge.listed(
            {"enabled": True, "apps": ["steam", "gone"]},
            {"firefox", "galaxy-companion-kde", "agent"}, set(), details)
        self.assertEqual([(row["id"], row["running"], row["chosen"]) for row in rows],
                         [("firefox", True, False), ("steam", False, True)])

    def test_a_closed_app_stays_listed(self):
        rows = background_apps_bridge.listed({"enabled": True, "apps": []}, set(),
                                             {"firefox", "uninstalled"}, details)
        self.assertEqual([(row["id"], row["running"], row["chosen"]) for row in rows],
                         [("firefox", False, False)])

    def test_choosing(self):
        application()
        with FakeTablet():
            bridge = BackgroundAppsBridge(present=lambda: {"steam", "firefox"}, details=details)
            bridge.active = True
            self.assertTrue(wait_until(lambda: len(bridge.apps) == 2))
            bridge.active = False
            bridge.choose("firefox", True)
            self.assertEqual(app_freeze.load()["apps"], ["steam", "firefox"])
            bridge.choose("steam", False)
            bridge.setEnabled(False)
            self.assertEqual(app_freeze.load(), {"enabled": False, "apps": ["firefox"]})
            self.assertFalse(bridge.enabled)
            self.assertEqual([row["chosen"] for row in bridge.apps], [True, False])

    def test_a_choice_that_cannot_be_saved_is_told(self):
        application()
        with FakeTablet() as tablet:
            bridge = BackgroundAppsBridge(present=set, details=details)
            told = []
            bridge.changeFailed.connect(told.append)
            (tablet.root / "config").mkdir(exist_ok=True)
            (tablet.root / "config/galaxy-companion-kde").write_text("in the way")
            bridge.setEnabled(False)
            self.assertEqual(len(told), 1)
            self.assertTrue(bridge.enabled)


if __name__ == "__main__":
    unittest.main()
