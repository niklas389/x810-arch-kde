# Galaxy Companion for KDE Plasma

Galaxy Companion brings the settings for your tablet's hardware together in one
app: S Pen actions, battery protection, screen mode, sound, fingerprints and
encryption. This is the version for KDE Plasma, built with Kirigami, of
[Galaxy Companion](https://github.com/kat1ewolf/galaxy-companion) for the
Galaxy Tab S9 Linux ports.

Only the window is new. Everything it reads and changes goes through
upstream's own Python modules, device profiles, session service, privileged
helpers and polkit actions, imported from where the `galaxy-companion-gts9p`
package installs them (`/usr/lib/galaxy-companion`). Nothing of upstream is
copied or modified here, so that package stays installed as the provider of
the logic.

## Layout

| Path | What |
|---|---|
| `galaxy-companion-kde` | Launcher; runs installed or from this directory |
| `galaxy_companion_kde/main.py` | Creates the application and registers the bridges with QML |
| `galaxy_companion_kde/pages.py` | The pages and the condition each is shown under |
| `galaxy_companion_kde/*_bridge.py` | One `QObject` for each page: properties, slots and signals for QML |
| `galaxy_companion_kde/hardware_service.py` | The state of upstream's session service, and whether it runs |
| `galaxy_companion_kde/boot_check.py` | The results of the check at each start, and the login reminder about a storage that is not encrypted |
| `galaxy_companion_kde/settings_bridge.py` | Upstream's GSettings (`io.github.agcarbajo.GalaxyCompanion`, in dconf) |
| `galaxy_companion_kde/keys.py` | The on-screen keyboard and key combinations of "Simulate a key" |
| `galaxy_companion_kde/background.py`, `helper.py`, `polling.py` | Reads off the GUI thread, `pkexec` runs, refresh while a page is on screen |
| `galaxy_companion_kde/restart.py` | Plasma's restart screen, for the pages that offer a restart |
| `galaxy_companion_kde/i18n.py` | Upstream's translation tables, in the language Plasma shows |
| `qml/` | `Main.qml` (window and sidebar), one file for each page, and the parts pages share |
| `tests/` | Tests that need no tablet |

The bridges are QML singletons of the module `GalaxyCompanion`: `App`,
`Preferences`, `Hardware`, `Actions`, `Home`, `Pen`, `CoverKeyboard`, `Sound`,
`SpeakerProtection`, `System`, `Dualboot`, `Fingerprint`, `Battery`, `Sensors`,
`Developer`, `Encryption`, `BackgroundApps`.

Upstream's logic answers through GLib's main loop (GSettings, D-Bus proxies,
`GLib.idle_add`, `Gio.Subprocess`). Qt runs that loop on Linux, so the modules
are used as they are; the window refuses to start if Qt was built without it
or `QT_NO_GLIB` would turn it off.

## Package

`packages/galaxy-companion-kde` installs this directory from the checkout:

| Installed | From |
|---|---|
| `/usr/bin/galaxy-companion-kde` | `galaxy-companion-kde` |
| `/usr/lib/galaxy-companion-kde/galaxy_companion_kde/` | `galaxy_companion_kde/` |
| `/usr/share/galaxy-companion-kde/qml/` | `qml/` |
| `/usr/share/applications/galaxy-companion-kde.desktop` | `galaxy-companion-kde.desktop` (`OnlyShowIn=KDE`) |

Upstream's GTK launcher is hidden on Plasma by `packages/galaxy-companion-gts9p`
itself, which adds `NotShowIn=KDE;` to upstream's desktop entry when it
repacks it. The GTK window stays installed and reachable as `galaxy-companion`.

It depends on `galaxy-companion-gts9p` (logic, session service, helpers,
polkit actions, icons, device profiles, settings schema), `pyside6`,
`qt6-declarative`, `kirigami`, `kirigami-addons`, `qqc2-desktop-style`,
`breeze-icons`, `python-gobject`, `glib2`, `dconf` and `polkit`. Written against
PySide6 6.12, Kirigami 6.33 and Kirigami Addons 1.16.

## Running it

Installed: "Galaxy Companion" in the application launcher, or
`galaxy-companion-kde`. From a checkout on the tablet:

    ./galaxy-companion-kde

`GALAXY_COMPANION_PAGE=battery ./galaxy-companion-kde` opens on a page.

Away from the tablet, upstream's package can be anywhere:
`GALAXY_COMPANION_LIB` names the directory holding its `galaxy_companion`
package, `GSETTINGS_SCHEMA_DIR` a directory with its compiled settings schema,
and `GALAXY_COMPANION_DEVICE=gts9pwifi` picks the device profile.

The window needs upstream's session service,
`galaxy-companion-hardware.service` (a systemd user unit, started over D-Bus
when the window asks for it). The S Pen, Cover keyboard, System and Sound
pages say so when it does not run, and what does not work without it.

## What is ported

| Page | What it has |
|---|---|
| Home | The device, its picture and model; battery, last sleep, S Pen, cover keyboard and startup check, each leading to its page; storage and memory in use and the system summary |
| S Pen | Picture and state of the pen, its information and battery, touch rejection and digitizer switches, remote features and mode, an action for the button and each air gesture, pointer mode, and a box to try the pen in (pressure, tilt, button) |
| Cover keyboard | The connected cover, the compatible covers, "Forget" for a remembered cover, an action for every special key, "Restore defaults" |
| Sound & vibration | Presets for the speakers, speaker protection status, vibration for notifications |
| Display & touch | Automatic brightness (`gts9p-auto-brightness`) and resetting what it learned, a fixed refresh rate of 60 Hz (the panel's power-saving drive, set through `kscreen-doctor`), the adaptive refresh rate (`gts9p-still-rate`: 60 Hz while nothing moves; always, only when the screen is bright, or off), screen mode (Vivid or Natural, with `gts9p-display-calibration`), increased touch sensitivity, double tap to wake. Not a page of upstream's: upstream has touch sensitivity on System and double tap on Battery |
| System | Torch and its brightness, an action for a double press and a hold of each hardware button, USB data |
| Dualboot | The saved systems with "On next restart" / "Restart now" / "Keep this system", the storage shares, restart into recovery or Download mode, switching without the password, factory reset |
| Fingerprint | The fingers fprintd has, adding one (it becomes "Fingerprint N"; progress, cancel), an optional name of one's own for each, testing, deleting, the diagnostics log |
| Background apps | Which apps are paused while the screen is off. Not a page of upstream's; shown when `/usr/libexec/gts9p-app-freeze` is there. See below |
| Encryption | Whether the tablet is encrypted, by what, the boot PIN, the recovery key, the copy of the header, what the next start is asked for and what came of the last PIN; asking for a new boot PIN or for the encryption at the next start, taking that back, Plasma's restart screen; the commands for what needs a key typed; a warning while the storage is not encrypted, when a locked tablet switches off, and what the check at the start found. Not a page of upstream's; shown when `/usr/bin/gts9p-encryption` (`packages/linux-gts9p`) is there. See below |
| Battery | Level and readings, charger, fast charging, charge limit, what the last sleep used, Wi-Fi in sleep, details |
| Sensors | Compass, accelerometer, gyroscope, magnetometer and ambient light, read while the page is on screen |
| Developer | USB and wireless debugging with the allowed computers, revoking them |
| About | Versions, the device profile and its features, credits |

An action is chosen in a dialog: the list of actions, and for three of them a
second step: an installed application (with a search), a key combination
(an on-screen keyboard, or the keys pressed on a real one), or a command.

Not ported, because they do not apply to the Arch image of the Tab S9+:

| Page | Upstream's condition, kept as it is |
|---|---|
| LED | the device has a notification LED |
| Android apps, Subsystems | `dnf` is installed (FEX and Droidloom come from Fedora packages) |
| Updates | the system is Ubuntu or Debian |
| Other | a Bixby key, or a charge limit on a device without a battery page |
| GNOME | lists GNOME Shell extensions; left out altogether |

Where one of the first four conditions holds anyway, the page is in the
sidebar and says that it is not part of this window.

Also not ported: the search over all settings (upstream collects the rows of
every page it has built; this window builds a page when it is opened), the
on-screen-keyboard vibration settings (they are for GNOME Shell's keyboard),
the cover keyboard's diagnostics window, and the S Pen and cover lines of
upstream's About window (the two pages show the same). From upstream 1.1.0:
the bug report and the panel's refresh rate on the Developer page, and the
fingerprint data warning with its Developer options.

## The Background apps page

Apps selected here are paused while the screen is off. Steam is selected by
default. Upstream has no such page.

- **The service.** `gts9p-app-freeze` (`app_freeze.py`, without Qt) runs in the
  session. Once every connected screen has been off for 30 seconds it watches
  the chosen applications for 10, and has systemd freeze those that do nothing
  (`systemctl --user freeze`). When a screen is on again it thaws them, within
  about a second; also when it ends, and at its start what an earlier run left
  frozen.
- **Left alone**, and looked at again every 30 seconds: an application that
  plays or records sound, runs a Steam game, moves more than 16 KiB/s over TCP,
  writes more than 64 KiB/s, or uses more than 15 % of a core. A download over
  UDP (HTTP/3) shows as writing.
- **What a frozen application misses.** Messages and notifications, until the
  screen is on. Servers may have closed its connections by then.
- **The choice** is `~/.config/galaxy-companion-kde/frozen-apps.json`; the
  service reads it each time.
- **The list.** Applications are recognised by their systemd unit
  (`app-NAME@….service`, `app-NAME-….scope`) and stay listed after they are
  closed. The service notes once a minute what runs while the screen is on, the
  page at once, in `~/.local/state/galaxy-companion-kde/seen-apps.json`. One that
  is uninstalled is no longer shown.

## The Encryption page

The page never takes a PIN, a passphrase or the recovery key. A key is added
to the volume only with one that is on it already, and other programs of a
desktop session may read along where one is typed. So the page leaves a
request, and the early boot asks for the new PIN on its own keyboard after
the tablet was opened as usual. The page's one text field takes the
partition's name, the yes that `gts9p-encryption encrypt` wants.

Two programs of `packages/linux-gts9p` stand between the page and
`gts9p-encryption`, because `pkexec` picks the polkit action by the program:

| Program | Words | Polkit |
|---|---|---|
| `/usr/libexec/gts9p-encryption-companion-state` | none: prints `gts9p-encryption state` | runs without a question |
| `/usr/libexec/gts9p-encryption-companion` | `request-pin`, `request-encrypt` (the typed name on its input), `cancel`, `accept-changes`, `switch-off-never`, `switch-off-4` (`8`, `12`, `24`, `48`), `state` | asks every time |

`gts9p-encryption encrypt` takes its yes from a person: at a terminal, or
from this helper, which hands on the name typed into the page's question
after polkit has asked. The command for a terminal is on the page too.

The rest of the page is about three protections of `packages/linux-gts9p`:

- **Startup check.** `gts9p-boot-check` compares, a minute after each start,
  the boot partitions with the installed package, and `recovery`, `vbmeta`
  and the encrypted root's header with what was last accepted. The page reads
  its results from `/var/lib/gts9p-arch/boot-check.result`, without root. "I
  made this change" accepts the last three; boot partitions that differ are
  never accepted, the package is installed again. The check shows simple
  tampering only: whoever replaces the boot partition can also fool it.
- **Automatic switch-off.** `gts9p-switch-off` switches the tablet off when it
  was locked or asleep for the chosen hours. Off by default.
- **The login notifications** are `gts9p-security-notice`'s, not this
  window's. "Remind me at login" is a file in the user's configuration
  (`gts9p-security/no-encryption-reminder`) that switches off the one about a
  storage without encryption; the one about changes cannot be switched off.

## Where it differs from the GTK window

- **Language.** Upstream speaks a language only if GNOME Shell's translation
  for it is installed, which on a Plasma system means always English. This
  window follows the locale (`i18n.py`). The texts upstream does not have are
  English only: the notes about the session service and a missing
  fingerprint reader, the Encryption page, and those named below.
- **Errors are shown.** Where upstream silently puts a switch back, this
  window also says why, with the helper's own message, in a notification at
  the bottom of the window. Two prompts that were dismissed stay silent, as
  upstream's are: USB data and the factory reset.
- **The session service.** Upstream's pages are empty or inert without it;
  here they say that it does not run.
- **Battery changes** always run `galaxy-companion-charge-limit` through
  `pkexec`. Upstream's window asks its session service when that runs, and the
  service runs the same helper. The saved choices are read again every two
  seconds while the page is on screen.
- **Speaker protection** is on the Sound page; upstream has it on its
  Developer page. The Developer page is shown only where debugging
  is installed or deep sleep is on; otherwise it would be empty.
- **Sleep mode.** Upstream's Developer page has a switch for what the kernel
  calls deep sleep. It is left out: light sleep, the kernel's name for the
  normal mode, already takes the whole processor to its deepest state, and the
  other one saves nothing more and has failed to wake. Where it was switched
  on before, the page offers the way back.
- **Equalizer.** The presets only, without the eight bands. Balanced is
  Samsung's original tuning, unchanged. Upstream shaped the other presets on
  top of it; they aren't measured from One UI.
- **System.** The USB data row says "while Linux is running" (upstream: "while
  Fedora runs").
- **Sensors.** Upstream's sentence about GNOME's automatic brightness is left
  out. The streams are upstream's own `SensorStream` (`Gio.Subprocess`), not
  a `QProcess`: it already parses and smooths the readings.
- **Dualboot.** Upstream has no confirmation window for a switch or a
  special restart: its polkit password is the confirmation, and "Switch
  systems without the password" removes that too. Here every one of them asks
  first and says what happens next (our own texts, English in every language); the description of the password switch
  is ours for the same reason. The factory reset asks with upstream's text.
  Also different: while something is being written every button of the page
  is disabled, and after a failure the helper's reason stays on screen above
  upstream's "It did not finish" line, which replaced it upstream. The
  systems are read when the page is opened (one password prompt unless
  switching without the password is on), not when the window starts.
- **Factory reset.** Upstream shows the row when its helper is installed.
  The helper refuses without GNOME Initial Setup, which the Arch image does
  not have, so the row is shown only when `/usr/libexec/gnome-initial-setup`
  exists too. It comes back by itself with a first-time setup the helper
  accepts.
- **Fingerprint.** When fprintd has no reader, or does not run, the page says
  that in place of the list; upstream shows its general "could not complete
  the request" text. There is no link to GNOME Settings' Users panel, and the
  page does not watch the lock screen (upstream stops an operation when
  GNOME's screen locks). Closing the window cancels a running operation first.
- **S Pen.** The test box draws from the window's tablet events. "Show the
  pen when it goes back in" has a note that the panel isn't available on
  Plasma: a GNOME Shell extension draws it.
- **Actions.** The whole row opens the chooser. The command dialog starts
  empty unless the row has a command (upstream fills in whatever the row's
  target is, an application's desktop file included). An application's icon
  comes from Breeze where upstream's name is not in it.
- **Slow reads** (the fuel gauge, UPower, `amixer`, adb's state) run off the
  GUI thread.

## What is GNOME-only in upstream

These are parts of the `galaxy-companion-gts9p` package that this window uses
or sits beside and that do nothing, or the wrong thing, on Plasma. None is
replaced here.

| Upstream | What it needs | On Plasma |
|---|---|---|
| `galaxy_companion/gnome.py`; the service's `gnome.enable_defaults_once` | GNOME Shell extensions | Skipped by the service itself when `gnome-shell` is not installed |
| Shell extensions `spen-dock@agcarbajo.github.io`, `dualboot@…`, `flashlight@…`, `galaxy-companion-haptics@agcarbajo` | GNOME Shell | Not loaded. The pen panel (`pen-dock-popup`), the quick-settings toggles and on-screen-keyboard vibration do not exist |
| `galaxy-companion-enable-haptics`, `galaxy-companion-haptics-enable.service` | `org.gnome.shell` settings | Nothing to enable |
| `galaxy-companion-adb-agent` | `org.gnome.ScreenSaver` for the lock state | Cannot tell that the screen is locked when a computer asks for USB debugging or file access |
| `led_engine.py` | `org.gnome.ScreenSaver`, `org.gnome.Mutter.IdleMonitor` | No LED on this tablet |
| `fingerprint_page.py` | `org.gnome.ScreenSaver`, GNOME Settings | Not used; see above |
| `keyboard_diagnostics.py` | `org.gnome.desktop.peripherals.touchpad`, `dpkg-query` | Not ported |
| `i18n.py` | GNOME Shell's translation catalogue to pick the language | Replaced by the locale in this window; the service's own texts stay English |
| The service's default key actions | `org.gnome.Settings.desktop`, `org.gnome.Nautilus.desktop`, upstream's own desktop entry | The defaults of Settings and Fn + F1 name applications the image does not have, and the Galaxy AI key opens the GTK window; choose others on the Cover keyboard page |
| The service's notification vibration | `eavesdrop='true'` on `org.freedesktop.Notifications` | dbus-broker, Arch's bus, does not deliver eavesdropped calls: probably no vibration |
| `galaxy-companion-factory-reset` | `/usr/libexec/gnome-initial-setup` | Refuses to schedule a reset; the row is hidden |
| `idle_refresh.py`, `galaxy-companion-idle-refresh` (1.1.0): 30 Hz while the screen is idle | `org.gnome.Mutter.IdleMonitor`, `org.gnome.Mutter.DisplayConfig`, `org.gnome.SessionManager` | Not ported: a switch for 60 Hz on Display & touch in its place; the Arch package leaves the service out. The kernel side (`msm.seamless_refresh`) is there, and KWin switches between the panel's refresh rates itself |
| The session service's slower poll with the display off (1.1.0) | `org.gnome.Mutter.DisplayConfig` `PowerSaveMode` | Stays at once a second on Plasma |

## Tests

    GALAXY_COMPANION_LIB=/usr/lib/galaxy-companion \
        python3 -m unittest discover -s tests -t .

They need PySide6, Kirigami, Breeze's icons and upstream's package, but no
tablet and no screen. The files upstream's modules read are created in a
temporary directory (`tests/fake_tablet.py`); the privileged helper, the
session service, the boot helpers, the encryption's helpers, Plasma's
restart screen, fprintd's client and the sensor streams
are stand-ins, and the settings are kept in memory. No helper of the tablet
is run, and nothing is sent to a fingerprint reader.

What they cover: every bridge against the fake tablet; the tables this window
repeats from upstream's GTK modules (which cannot be imported without GTK)
against upstream's source; that every translated text is one upstream has and
every icon exists; and the window itself, loaded without a screen: every page
at 1400×876, 876×1400 and 420×760 without a warning from these files, and the
taps that matter (a confirmation before USB debugging, the factory
reset, deleting a fingerprint, a boot PIN and encrypting; a switch that goes back after a refusal;
choosing an action, an application and a key; a system switch; the pen's test
box).

`COMPANION_KDE_SCREENSHOTS=<directory>` also saves a picture of every page.

## License

MIT, like upstream.
