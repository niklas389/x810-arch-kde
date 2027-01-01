# SPDX-License-Identifier: MIT
import tempfile
import unittest

from tests.fake_tablet import FakeTablet, application, wait_for

from galaxy_companion_kde import VERSION, home_bridge
from galaxy_companion_kde.home_bridge import HomeBridge

PAGES = [{"name": name} for name in ("home", "pen", "encryption", "battery")]


class Home(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)

    def read(self, pages=PAGES):
        bridge = HomeBridge(pages)
        bridge.refresh()
        self.assertTrue(wait_for(bridge.statusChanged))
        return bridge

    def test_the_battery_and_the_last_sleep(self):
        status = self.read().status
        self.assertEqual(status["battery"], {
            "value": "76 %", "note": "Fast charging · 1 h 2 min until full · +10.5 W · 31 °C"})
        self.assertEqual(status["sleep"]["value"], "8 h 0 min")

    def test_what_the_tablet_does_not_have_is_left_out(self):
        bridge = HomeBridge([{"name": "home"}])
        self.assertEqual(bridge.status["battery"], home_bridge.NOTHING)
        self.assertEqual(bridge.shows, {"pen": False, "keyboard": False})
        self.assertTrue(bridge.emptyNote)
        status = home_bridge.read_status(["home"], home_bridge.facts())
        for name in ("battery", "sleep", "check"):
            self.assertEqual(status[name], home_bridge.NOTHING)
        self.assertEqual(self.read().emptyNote, "")

    def test_the_lower_card(self):
        fixed = {"memory": "12 GB", "processor": "P", "system": "Arch", "kernel": "K"}

        class Disk:
            free, total = 200 * 1000**3, 400 * 1000**3
        found = {row["title"]: (row["value"], row["note"])
                 for row in home_bridge.rows(fixed, lambda _path: Disk)}
        self.assertEqual(found["Storage"], ("200 GB free", "400 GB total"))
        self.assertEqual(found["Memory"][0], "12 GB")
        self.assertRegex(found["Memory"][1], r"^[0-9.]+ GB of [0-9.]+ GB in use$")
        self.assertEqual(found["Galaxy Companion"], (VERSION, ""))

        def refuse(_path):
            raise OSError
        self.assertNotIn("Storage", [row["title"] for row in home_bridge.rows(fixed, refuse)])

    def test_memory(self):
        with tempfile.NamedTemporaryFile("w+") as file:
            file.write("MemTotal:  12000000 kB\nMemFree: 1 kB\nMemAvailable: 9000000 kB\n")
            file.flush()
            self.assertEqual(home_bridge.memory(file.name),
                             (3000000 * 1024, 12000000 * 1024))
            file.truncate(10)
            self.assertIsNone(home_bridge.memory(file.name))
        self.assertIsNone(home_bridge.memory("/nonexistent"))


if __name__ == "__main__":
    unittest.main()
