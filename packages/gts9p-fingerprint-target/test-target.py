#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run the target in a KWin of its own, without a screen, a reader or this
computer's session: private buses, stand-ins for Galaxy Companion's service,
logind and fprintd, and pictures of what KWin shows.
    test-target.py PROGRAM ANIMATIONS OUT_DIR [--locked]"""
import json, os, signal, subprocess, sys, tempfile, time
from pathlib import Path

if len(sys.argv) > 1 and sys.argv[1] == "--inside":
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    program, animations, out, locked = sys.argv[2], sys.argv[3], Path(sys.argv[4]), "--locked" in sys.argv
    NAME = "io.github.agcarbajo.GalaxyCompanion.Hardware"
    PATH = "/io/github/agcarbajo/GalaxyCompanion/Hardware"
    TARGET = "io.github.agcarbajo.GalaxyCompanion.FingerprintTarget1"
    PROPS = "org.freedesktop.DBus.Properties"
    session = Gio.bus_get_sync(Gio.BusType.SESSION)
    system = Gio.bus_get_sync(Gio.BusType.SYSTEM)
    log, failed = [], []
    state = {"SensorRect": GLib.Variant("(iiii)", (798, 2535, 155, 155)), "Active": GLib.Variant("b", False),
             "Illuminated": GLib.Variant("b", False), "Owner": GLib.Variant("s", "fallback")}
    XML = f"""<node><interface name="{TARGET}">
      <property name="SensorRect" type="(iiii)" access="read"/><property name="Active" type="b" access="read"/>
      <property name="Illuminated" type="b" access="read"/><property name="Owner" type="s" access="read"/>
      <method name="ClaimTarget"><arg type="s" direction="in"/></method><method name="ReleaseTarget"/>
      <method name="SetTargetVisible"><arg type="b" direction="in"/></method>
      <method name="Presented"><arg type="t" direction="in"/></method>
      <signal name="LightRequested"><arg type="t"/></signal><signal name="LightReleased"/></interface></node>"""
    busy = [True]

    def change(**values):
        new = {k: v if isinstance(v, GLib.Variant) else GLib.Variant("b", v) for k, v in values.items()}
        state.update(new)
        session.emit_signal(None, PATH, PROPS, "PropertiesChanged", GLib.Variant("(sa{sv}as)", (TARGET, new, [])))

    def called(_c, _s, _p, _i, method, args, invocation):
        log.append((time.monotonic(), method, *args.unpack()))
        if method == "ClaimTarget" and busy[0]:
            invocation.return_dbus_error("io.github.agcarbajo.GalaxyCompanion.Error.Busy", "fallback draws the target")
            return
        invocation.return_value(None)
        if method == "ClaimTarget":
            change(Owner=GLib.Variant("s", args.unpack()[0]))

    session.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], called, lambda *a: state[a[4]], None)

    L = "org.freedesktop.login1"
    def manager(_c, _s, _p, _i, _m, _a, invocation):
        invocation.return_value(GLib.Variant("(o)", ("/org/freedesktop/login1/user/u",)))
    system.register_object("/org/freedesktop/login1", Gio.DBusNodeInfo.new_for_xml(
        f'<node><interface name="{L}.Manager"><method name="GetUser"><arg type="u" direction="in"/>'
        '<arg type="o" direction="out"/></method></interface></node>').interfaces[0], manager, None, None)
    system.register_object("/org/freedesktop/login1/user/u", Gio.DBusNodeInfo.new_for_xml(
        f'<node><interface name="{L}.User"><property name="Display" type="(so)" access="read"/></interface></node>'
    ).interfaces[0], None, lambda *a: GLib.Variant("(so)", ("1", "/org/freedesktop/login1/session/s")), None)
    system.register_object("/org/freedesktop/login1/session/s", Gio.DBusNodeInfo.new_for_xml(
        f'<node><interface name="{L}.Session"><property name="LockedHint" type="b" access="read"/></interface></node>'
    ).interfaces[0], None, lambda *a: GLib.Variant("b", locked), None)

    def wait(seconds):
        loop = GLib.MainLoop()
        GLib.timeout_add(int(seconds * 1000), loop.quit)
        loop.run()

    def check(what, good):
        print(("ok      " if good else "FAILED  ") + what, flush=True)
        if not good:
            failed.append(what)

    def own(bus, name):
        bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName",
                      GLib.Variant("(su)", (name, 4)), None, 0, 2000, None)

    from PySide6.QtGui import QImage, QPainter

    def picture(name, save=True):
        """What KWin shows, whole."""
        r, w = os.pipe()
        fds = Gio.UnixFDList.new_from_array([w])
        reply, _ = session.call_with_unix_fd_list_sync(
            "org.kde.KWin", "/org/kde/KWin/ScreenShot2", "org.kde.KWin.ScreenShot2", "CaptureWorkspace",
            GLib.Variant("(a{sv}h)", ({"native-resolution": GLib.Variant("b", True)}, 0)), None, 0, 10000, fds, None)
        info = reply.unpack()[0]
        need = info["stride"] * info["height"]
        data = b""
        while len(data) < need:
            part = os.read(r, need - len(data))
            if not part:
                break
            data += part
        os.close(r)
        image = QImage(data, info["width"], info["height"], info["stride"], QImage.Format(info["format"])).copy()
        if save:        # takes a second or more with a wallpaper
            image.save(str(out / f"{name}.png"))
        return image

    def box(image, before):
        """Where two pictures differ: (left, top, right, bottom), or None."""
        a = image.convertToFormat(QImage.Format.Format_RGB32); b = before.convertToFormat(QImage.Format.Format_RGB32)
        if a.size() != b.size():
            return "sizes"
        if locked:      # the clock of the lock screen is no part of this
            around = QPainter(a)
            for x, y, w, h in ((0, 0, 2500, 1752), (2500, 0, 300, 700), (2500, 1050, 300, 702)):
                around.drawImage(x, y, b, x, y, w, h)
            around.end()
        rows = [y for y in range(a.height()) if bytes(a.constScanLine(y)) != bytes(b.constScanLine(y))]
        if not rows:
            return None
        left, right = a.width(), 0
        for y in rows:
            p, q = bytes(a.constScanLine(y)), bytes(b.constScanLine(y))
            n = next(i for i in range(len(p)) if p[i] != q[i]) // 4
            m = next(i for i in range(len(p) - 1, -1, -1) if p[i] != q[i]) // 4
            left, right = min(left, n), max(right, m)
        return left, rows[0], right + 1, rows[-1] + 1

    def near(found, wanted, slack=2):
        return isinstance(found, tuple) and all(abs(a - b) <= slack for a, b in zip(found, wanted))

    own(system, L)
    own(system, "net.reactivated.Fprint")
    backlight = out / "backlight"
    backlight.mkdir(exist_ok=True)
    (backlight / "fod_kernel_dim").write_text("1\n")
    (backlight / "fod_dim_round").write_text("0\n")
    env = {**os.environ, "GTS9P_TARGET_BACKLIGHT": str(backlight), "GTS9P_TARGET_ANIMATIONS": animations}
    done = subprocess.run([program], env=env, capture_output=True, text=True, timeout=10)
    check("leaves without a kernel that darkens", done.returncode == 0 and "no fingerprint target" in done.stderr)
    (backlight / "fod_dim_round").write_text("1\n")

    wait(2)
    empty = picture("0-empty")
    process = subprocess.Popen([program], env=env)
    wait(1)
    check("nothing is asked of a service that is not there", not log)
    own(session, NAME)
    wait(1)
    check("claims the target", [e[1:] for e in log] == [("ClaimTarget", "plasma")])
    log.clear()
    busy[0] = False
    change(Owner=GLib.Variant("s", ""))
    wait(1.5)
    check("claims again when the other one lets go", [e[1:] for e in log] == [("ClaimTarget", "plasma")])
    log.clear()

    # the reader's rectangle, as the panel lies: x from the top, y from the right
    lying = (2535, 1752 - 798 - 155, 2535 + 155, 1752 - 798)
    waiting = picture("1-claimed")
    if locked:
        found = box(waiting, empty)
        check(f"locked: the target shows above the lock screen {found}", isinstance(found, tuple) and
              found[0] >= lying[0] - 3 and found[2] <= lying[2] + 3)
    else:
        check("an empty window shows nothing", box(waiting, empty) is None)
    change(Active=True)
    wait(0.8)
    check("tells that the target shows", [e[1:] for e in log] == [("SetTargetVisible", True)])
    armed = picture("2-armed")
    if not locked:
        found = box(armed, empty)
        check(f"the symbol is over the reader {found}", isinstance(found, tuple) and found[0] >= lying[0] and
              found[1] >= lying[1] and found[2] <= lying[2] and found[3] <= lying[3])

    def light(token, wanted, name):
        log.clear()
        start = time.monotonic()
        session.emit_signal(None, PATH, TARGET, "LightRequested", GLib.Variant("(t)", (token,)))
        wait(0.4)
        said = [e for e in log if e[1] == "Presented"]
        took = (said[0][0] - start) * 1000 if said else -1
        check(f"{name}: Presented once, with its token, after {took:.0f} ms", [e[2] for e in said] == [token])
        change(Illuminated=True)
        image = picture(name)
        if not locked:
            found = box(image, empty)
            check(f"{name}: the disc is on the reader {found}, wanted {wanted}", near(found, wanted))
            mid = image.pixelColor((wanted[0] + wanted[2]) // 2, (wanted[1] + wanted[3]) // 2)
            check(f"{name}: the disc is white", mid.red() == mid.green() == mid.blue() == 255)
        session.emit_signal(None, PATH, TARGET, "LightReleased", None)
        change(Illuminated=False)
        wait(0.3)

    light(4_294_967_297, lying, "3-lit")
    if not locked:
        check("the symbol is back after the light", box(picture("4-after"), armed) is None)

    log.clear()
    session.emit_signal(None, PATH, TARGET, "LightRequested", GLib.Variant("(t)", (77,)))
    wait(2.2)
    check("a boost that never comes: the disc goes out", box(picture("5-overdue"), armed) is None)

    system.emit_signal(None, "/net/reactivated/Fprint/Device/0", "net.reactivated.Fprint.Device", "VerifyStatus",
                       GLib.Variant("(sb)", ("verify-no-match", True)))
    wait(0.12)
    first = picture("6-no-match-begins", save=False)
    wait(0.5)
    wrong = picture("6-no-match", save=False)
    wrong.save(str(out / "6-no-match.png"))
    check("a refused finger shows, and moves", box(wrong, armed) is not None and box(wrong, first) is not None)
    wait(1.5)
    found = box(picture("7-again"), armed)
    check(f"and the symbol comes back {found}", found is None)

    # No light was asked for since: a scan that was called off, not a finger.
    system.emit_signal(None, "/net/reactivated/Fprint/Device/0", "net.reactivated.Fprint.Device", "VerifyStatus",
                       GLib.Variant("(sb)", ("verify-no-match", True)))
    wait(0.6)
    check("a scan that is called off shows nothing", box(picture("7-called-off", save=False), armed) is None)

    if not locked:
        outputs = json.loads(subprocess.run(["kscreen-doctor", "-j"], capture_output=True, text=True).stdout)["outputs"]
        name = outputs[0]["name"]
        x, y, w, h = 798, 2535, 155, 155
        # As seen on the tablet with the overlay before this one.
        want = {"left": (x, y, x + w, y + h), "right": (1752 - x - w, 2800 - y - h, 1752 - x, 2800 - y),
                "inverted": (2800 - y - h, x, 2800 - y, x + w), "none": lying}
        for number, (way, wanted) in enumerate(want.items()):
            change(Active=False)
            subprocess.run(["kscreen-doctor", f"output.{name}.rotation.{way}"], capture_output=True)
            wait(1.5)
            empty = picture(f"8-{way}-empty")
            change(Active=True)
            wait(0.5)
            light(100 + number, wanted, f"8-{way}")
        subprocess.run(["kscreen-doctor", f"output.{name}.scale.1.75"], capture_output=True)
        change(Active=False)
        wait(1.5)
        empty = picture("9-scaled-empty")
        change(Active=True)
        wait(0.5)
        light(200, lying, "9-scaled")
    log.clear()
    change(Active=False)
    wait(0.5)
    check("tells that the target is gone", [e[1:] for e in log] == [("SetTargetVisible", False)])
    if not locked:
        check("and shows nothing", box(picture("10-idle"), empty) is None)
    check("still running", process.poll() is None)
    process.terminate()
    process.wait(5)
    print("failed: " + "; ".join(failed) if failed else "all as expected", flush=True)
    os._exit(1 if failed else 0)

program, animations, out = (str(Path(p).resolve()) for p in sys.argv[1:4])
Path(out).mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix="gts9p-target-") as runtime:
    os.chmod(runtime, 0o700)
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG")}
    env.update(HOME=runtime, XDG_RUNTIME_DIR=runtime, XDG_CONFIG_HOME=runtime + "/config", XDG_CACHE_HOME=runtime + "/cache",
               KWIN_SCREENSHOT_NO_PERMISSION_CHECKS="1", QT_LOGGING_RULES="kwin*=false", XDG_CURRENT_DESKTOP="KDE")
    system = subprocess.Popen(["dbus-daemon", "--session", "--nofork", f"--address=unix:path={runtime}/system"], env=env)
    env["DBUS_SYSTEM_BUS_ADDRESS"] = f"unix:path={runtime}/system"
    time.sleep(0.3)
    inside = ["python3", str(Path(__file__).resolve()), "--inside", program, animations, out, *sys.argv[4:]]
    kwin = ["kwin_wayland", "--virtual", "--width", "2800", "--height", "1752", "--no-global-shortcuts",
            "--socket", "target-test", "--exit-with-session"]
    script = Path(runtime, "inside.sh")
    script.write_text("#!/bin/sh\n" + " ".join(f"'{a}'" for a in inside) + f"\necho $? > '{runtime}/rc'\n")
    script.chmod(0o755)
    if "--locked" in sys.argv:
        kwin.insert(1, "--lockscreen")
    try:
        subprocess.run(["dbus-run-session", "--", *kwin, str(script)], env=env, timeout=150)
        code = int(Path(runtime, "rc").read_text())
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"FAILED  the test did not end: {error!r}")
        code = 1
    system.send_signal(signal.SIGTERM)
sys.exit(code)
