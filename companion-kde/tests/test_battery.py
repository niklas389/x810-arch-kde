# SPDX-License-Identifier: MIT
import unittest

from tests.fake_tablet import FakeTablet, application, settle, wait_for

from galaxy_companion_kde import battery_bridge, last_sleep
from galaxy_companion_kde.battery_bridge import BatteryBridge


class Readings(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)

    def shown(self):
        return battery_bridge.readings(battery_bridge.read_snapshot())

    def test_charging(self):
        shown = self.shown()
        self.assertEqual(shown["level"], 76)
        self.assertEqual(shown["levelText"], "76 %")
        self.assertEqual(shown["status"], "Fast charging · 1 h 2 min until full")
        self.assertEqual(shown["charger"],
                         "USB Power Delivery with PPS · 9.0 V · 5.00 A (45 W)")
        self.assertEqual(shown["power"], "+10.5 W")
        self.assertTrue(shown["fastChargePresent"])
        self.assertEqual(shown["fastChargeState"], "In use")
        details = {row["title"]: row["value"] for row in shown["details"]}
        self.assertEqual(details, {
            "Voltage": "4.21 V", "Average voltage": "4.20 V", "Current": "+2.50 A",
            "Average current": "+2.40 A", "Temperature": "31.2 °C", "Health": "95 %",
            "Charge cycles": "41", "Design capacity": "10,090 mAh",
            "Full charge capacity": "9,585 mAh", "Design voltage": "up to 4.47 V",
            "Charge thresholds": "No limit", "Technology": "Lithium-ion",
        })

    def test_the_last_sleep(self):
        self.assertEqual(self.shown()["lastSleep"], {
            "value": "8 h 0 min", "note": "Battery used: 1.0 % (0.13 % per hour)"})
        for line, value, note in (
                ("1500000 20090 20080 -9 -9", "25 min", "Battery used: 0.0 %"),
                ("20000 20090 20092 -9 -9", "Less than a minute", "Battery used: 0.0 %"),
                ("7200000 10000 15000 9 9", "2 h 0 min", "Charged by 19.9 %"),
                ("0 0 0 0 0", "", ""), ("", "", "")):
            self.tablet.write("gauge", {"last_sleep": line})
            self.assertEqual(self.shown()["lastSleep"], {"value": value, "note": note}, line)
        (self.tablet.root / "gauge/last_sleep").unlink()
        self.assertIsNone(last_sleep.read())

    def test_on_battery(self):
        self.tablet.write("power_supply/sm5714-battery",
                          {"status": "Discharging", "current_now": "-640000"})
        self.tablet.write("power_supply/sm5714-usb", {"online": "0"})
        self.tablet.write("parameters", {"active": "N"})
        self.tablet.upower = (0, 20000)
        shown = self.shown()
        self.assertEqual(shown["status"], "On battery · about 5 h 33 min left")
        self.assertEqual(shown["charger"], "Not plugged in")
        self.assertEqual(shown["fastChargeState"], "")
        details = {row["title"]: row["value"] for row in shown["details"]}
        self.assertEqual(details["Current"], "-640 mA")

    def test_holding_at_the_limit(self):
        self.tablet.write("power_supply/sm5714-battery", {
            "status": "Not charging", "capacity": "80",
            "charge_control_end_threshold": "80", "charge_control_start_threshold": "75"})
        shown = self.shown()
        self.assertEqual(shown["status"], "Plugged in · holding at the 80 % limit")
        details = {row["title"]: row["value"] for row in shown["details"]}
        self.assertEqual(details["Charge thresholds"], "Stops at 80 %, resumes below 75 %")

    def test_missing_readings_have_no_row(self):
        battery = self.tablet.root / "power_supply/sm5714-battery"
        for name in ("capacity", "voltage_now", "temp", "cycle_count"):
            (battery / name).unlink()
        (self.tablet.root / "parameters/fast_charge").unlink()
        shown = self.shown()
        self.assertEqual(shown["levelText"], "Unknown")
        self.assertEqual(shown["power"], "")
        self.assertEqual(shown["fastChargeState"], "Unavailable")
        titles = [row["title"] for row in shown["details"]]
        for title in ("Voltage", "Temperature", "Charge cycles"):
            self.assertNotIn(title, titles)


class Changes(unittest.TestCase):
    def setUp(self):
        application()
        self.tablet = FakeTablet()
        self.tablet.__enter__()
        self.addCleanup(self.tablet.__exit__, None, None, None)
        self.bridge = BatteryBridge(privileged=self.tablet.privileged)
        self.failures = []
        self.bridge.changeFailed.connect(self.failures.append)

    def test_features_of_the_tab_s9_plus(self):
        features = self.bridge.features
        self.assertTrue(features["chargeLimit"] and features["fastCharge"]
                        and features["doubleTap"] and features["wifiSleep"])
        self.assertEqual(features["levels"][0], "50 %")
        self.assertEqual(features["levels"][-1], "95 %")
        self.assertIn("(USB PD PPS)", features["fastChargeDescription"])

    def test_defaults_without_saved_choices(self):
        self.assertEqual(self.bridge.settings, {
            "limitEnabled": False, "limitIndex": 6,   # 80 %, upstream's default
            "fastCharge": True,                       # what the driver does
            "doubleTap": False, "wifiSleep": False})

    def test_charge_limit_runs_the_helper(self):
        self.bridge.setChargeLimit(True, 4)
        self.assertEqual(self.tablet.helper_runs, [["charge-limit", "set", "on", "70"]])
        self.assertTrue(self.bridge.settings["limitEnabled"])
        settle()
        self.assertEqual(self.failures, [])
        self.assertEqual(self.bridge.settings["limitIndex"], 4)
        self.assertTrue(self.bridge.settings["limitEnabled"])

    def test_switches_run_the_helper(self):
        self.bridge.setFastCharge(False)
        self.bridge.setDoubleTap(True)
        self.bridge.setWifiSleep(True)
        self.assertEqual(self.tablet.helper_runs, [
            ["charge-limit", "fast-charge", "off"], ["charge-limit", "double-tap", "on"],
            ["charge-limit", "wifi-sleep", "on"]])
        settle()
        settings = self.bridge.settings
        self.assertEqual((settings["fastCharge"], settings["doubleTap"], settings["wifiSleep"]),
                         (False, True, True))

    def test_refusal_restores_the_switch_and_tells_the_user(self):
        self.tablet.helper_failure = "not authorized"
        changes = []
        self.bridge.settingsChanged.connect(
            lambda: changes.append(self.bridge.settings["fastCharge"]))
        self.bridge.setFastCharge(False)
        settle()
        self.assertEqual(changes, [False, True])
        self.assertEqual(self.failures, ["Couldn't change it: not authorized"])

    def test_refresh_leaves_a_pending_change_alone(self):
        self.bridge.setDoubleTap(True)
        self.bridge.refresh()
        self.assertTrue(self.bridge.settings["doubleTap"])
        settle()
        self.assertTrue(self.bridge.settings["doubleTap"])

    def test_refresh_shows_a_change_made_elsewhere(self):
        from galaxy_companion import charge_limit
        charge_limit.save(True, 60, self.tablet.limit_state)
        self.bridge.refresh()
        self.assertEqual((self.bridge.settings["limitEnabled"], self.bridge.settings["limitIndex"]),
                         (True, 2))

    def test_active_page_gets_readings(self):
        self.assertEqual(self.bridge.readings["levelText"], "")
        self.bridge.active = True
        self.addCleanup(setattr, self.bridge, "active", False)
        self.assertTrue(wait_for(self.bridge.readingsChanged))
        self.assertEqual(self.bridge.readings["levelText"], "76 %")
        self.assertEqual(self.bridge.readings["levelNote"], "The battery is at 76 %")


if __name__ == "__main__":
    unittest.main()
