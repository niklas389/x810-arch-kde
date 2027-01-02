# Status

What holds now, 2026-12-31. "Works" means seen on the tablet; what was only
seen in a virtual machine or on another computer says so. Measurements and how each
result was found are in the [logs](#logs). Open tasks are in [PLAN.md](PLAN.md).

## What is installed

| Part | State |
|---|---|
| System | Arch Linux ARM, the only system since 2026-12-28 |
| Kernel | `linux-gts9p` 7.4.0-75 (build r89), mainline 7.4 with the patch series. Installed 2027-01-02, not started yet; -74 is the same kernel and runs; a computer, a USB stick and a monitor were tried with -59, sound not since -57 |
| Device packages | `gts9p-device` 1.0.982-42, `gts9p-sensors` 0.4.4-5, `gts9p-fingerprint-target` 0.1.0-3, `vulkan-freedreno` 26.3.3-1.1, `qqc2-desktop-style` 6.33.0-1.1 |
| Galaxy Companion | `galaxy-companion-kde` 0.6.5, `galaxy-companion-gts9p` 1.1.0.166-31 |
| Bootloader | One UI 7's `abl` (`X810XXS5CYG1`), unlocked; never replaced or locked |
| Other firmware | One UI 9 (`X810XXS6FZL2`); `vbmeta` with verification disabled |
| Recovery | OrangeFox R12 with our device-tree fix, and without entries for `persist`, `efs` and `sec_efs` |
| Packages | `[x810]`, our signed repository in `/var/lib/x810-repo`, comes first in `pacman.conf` |

Storage:

| Partition | Use |
|---|---|
| `linuxroot`, 223.7 GiB | The encrypted root file system |
| `super`, 10.9 GiB | Swap, with a new random key at every start |
| `userdata`, 256 MiB | Not used by Linux |

Installed on 2026-12-31, not fully seen yet:

- The startup check ran at its first start: the boot partitions match the
  package. Its notifications, the automatic switch-off and the reminder while
  the storage is not encrypted were not seen on the tablet yet.
- The smaller number pad works. The progress and countdown screens at the start
  were seen in a virtual machine only.

## What works

Most of this was seen on the test installation before 2026-12-28. The present
installation has the same packages.

| Area | State |
|---|---|
| Desktop | Plasma 6.8 on Wayland, Adreno 740, 120/60/30/24/10 Hz, touch, S Pen with button and hover circle, rounded corners. Smooth scrolling since 2026-12-31 |
| Start | 1.7 s kernel, 17.8 s to the desktop's login. Password at the first login, finger afterwards |
| Encryption | Root opened by the PIN (about 1 s after the last digit) or the recovery key; the PIN set and changed at a start |
| Wi-Fi, Bluetooth | Work. In sleep Wi-Fi is off, or stays connected if chosen |
| Awake, screen off | About 70 mA (median; average 90 to 104 mA), 166 to 175 mA before -59 |
| Sleep | The processor reaches its deepest state; 0.05 to 0.23 % battery per hour in a night of 9.4 hours with -65 (2027-01-01), about 0.85 % before -58 |
| Sound | Speakers with Samsung's tuning, microphones |
| Cameras | All three, in Snapshot |
| Fingerprint | Enrolment, lock screen, `sudo` |
| USB-C | Monitor at 3840x2160 and 60 Hz, sleep with a monitor, USB sticks. File transfer to a computer after "Allow" on the tablet, as "USB data" in the Companion permits (since 2027-01-02; copying not confirmed yet) |
| Charging | Fast charging with a PPS charger: 5.5 A, 23 W into the battery; 66 to 90 % in 29 minutes, battery at most 30.9 °C |
| Storage | 1.6 to 1.8 GB/s for large files, encrypted ([STORAGE-SPEED.md](STORAGE-SPEED.md)) |
| Memory | 10.88 GiB usable; compressed swap in memory first (zswap), then `super` |
| Video | H.264, HEVC, VP9 and AV1 decoded in hardware through ffmpeg; Firefox uses it for H.264 and HEVC only |
| Power | Temperature alarms, watchdog, charge voltage lowered with battery age, three power profiles; battery health (estimated from the cycles until it is measured), cycles, power and time left in UPower |
| Applications | Galaxy Companion, Obsidian, 1Password (starts and updates itself; signing in not tried yet), Steam for ARM64 (one game played with the ARM Proton) |

## Known problems

- **Scrolling** still has single late frames, mostly with fast flicks: 0.6 % of
  the frames in Steam, 2.0 % with fast flicks.
- **Idle power.** With the screen on, a still picture draws about 2.7 W at
  120 Hz. The 60 Hz drive saves 0.6 to 0.8 W. With -67 the kernel can use it by itself
  while nothing moves (Galaxy Companion 0.6.0); on the tablet since
  2027-01-01. Below about level 150 each change shows a very slight flicker.
- **Standby drain** is down since two supplies go off in sleep (-58): 0.07 % per hour over 4.4 hours
  (-67), before it was 0.85. The exact figure of a whole night is missing.
- **Fast charging heats its chip near the end**: 82.5 °C shortly before 90 %, about 50 °C before.
  It stops by itself at 90 °C. Cause in the log of 2027-01-02; 0247 in -73 corrects it in a model, not seen on the tablet yet.
- **Warm and cool battery**: since -69 a warm one (from 42 °C) is charged to 4.15 V instead of
  4.38 V, and a cool one (up to 15 °C) with 2.35 A at most, as on the stock system. Not seen at
  these temperatures yet.
- **S Pen** sometimes goes dead in a window until it is lifted away from the screen, or keeps
  hold of what it let go of. Most likely KWin's bugs 522419 and 526831; the fix is left to KDE.
- **"Ignore finger touches while hovering"** has no effect up to -73: nothing in the kernel asked for
  it. 0248 in -74 corrects it, not seen on the tablet yet.
- **GPS** works (2027-01-02), with A-GPS: the modem gets the time and predicted orbits, by default from
  GrapheneOS's server. Galaxy Companion has a page to test it and to choose the server. How much sooner it finds
  the position is not measured.
- **Short freezes of the picture, up to a second**, are possible when the GPU has just come on, mostly
  with the Sensors page open: the driver lost an answer. 0249 in -74 corrects it, not seen on the tablet yet.
- **Automatic brightness** (Plasma's) swung in dim light: the light on the sensor jumps, and
  Plasma follows. `gts9p-sensors` 0.4.4-5 reports only lasting changes; the effect is not seen yet.
- **"Not recognised" right after a wake, without a finger**: a scan that was called off, shown as a
  failed one. Corrected in `gts9p-fingerprint-target` -3 (installed 2027-01-02), effect not seen yet.
- **Fingerprint at the lock screen**: to be counted again after some days. Since the reader's place
  is right (2027-01-01) the first try matched in 7 of 8 cases, before in 13 of 34. A finger
  enrolled before that has to be enrolled again.
- **Power key at the login screen.** With the display off but the tablet awake,
  the first press shows the picture briefly and sends the tablet to sleep; the
  second wakes it. After a normal sleep the picture comes with the first press,
  up to about 3 s later.
- **GTK 4 programs** draw with the graphics processor again. A test drew 0 of 184
  switches wrong (24 of 280 before the fix); nobody has looked at everyday
  programs yet.
- **The pen's hover circle** works with exactly one KWin version. After a KWin
  update, `gts9p-pen-cursor` has to be rebuilt.
- **Restarting the login screen** with `systemctl restart plasmalogin` can leave
  it frozen. Stop it, wait, then start it.

## Encryption in detail

- The root is a LUKS2 volume (aes-xts, 512-byte sectors) that the storage
  controller encrypts, through `dm-inlinecrypt`. `cryptsetup status`, `refresh`
  and re-encrypting the running root are not expected to work on that mapping;
  everything in the header does.
- Two keys open it: the PIN (key slot 0, through slot 15 of the secure element)
  and the recovery key (key slot 2).
- An encryption that is interrupted and goes on was seen in the virtual machine
  and on files only.

**While the root has its PIN, no test may write to the secure element.** A write
to slot 15 replaces the PIN's value. A write to slot 14 stores a record without
slot 15's state and breaks the PIN as well (seen on the tablet on 2026-12-30,
with test values). Only the recovery key opens the tablet then. The rules are in
CLAUDE.md, section Weaver.

- `qcomtee` must stay loaded after the early boot has used it, or the
  fingerprint reader does not start until the next boot.
- Not seen: a read or a write during a wait, whether a wait holds other slots,
  and waits after the seventh wrong PIN.
- The secure element keeps a removed PIN's value until another PIN is set.

## Permissions for tests

The owner treats this installation as a test system (since 2026-12-29). `boot`,
`init_boot` and `vendor_boot` may be written as tests need. Every other
partition write needs the owner's yes. The secure element's command lists are
not relaxed by this, and its irreversible lock is never triggered.

## Logs

Kept as written at the time; later entries correct earlier ones.

| Log | Contents |
|---|---|
| [2026-12-23](log/2026-12-23.md) | Inventory, One UI 9's reserved bus, TWRP, first Linux starts, sound, first monitor and fingerprint findings |
| [2026-12-24](log/2026-12-24.md) | Own kernel, mainline 7.4, Bluetooth, One UI's last start, battery gauge, monitor solved |
| [2026-12-25](log/2026-12-25.md) | Fingerprint works, darkening in the kernel, memory given back, USB controller and monitor, splash |
| [2026-12-26](log/2026-12-26.md) | Boot picture, sleep with a monitor, Wi-Fi in sleep, video decoder, watchdog and alarms, scrolling; up to 2026-12-28 |
| [2026-12-28](log/2026-12-28.md) | Release installation, Steam, speakers, pen, brightness, Galaxy Companion |
| [2026-12-29](log/2026-12-29.md) | Early boot, the secure element, storage speed, idle power and the 60 Hz drive |
| [2026-12-30](log/2026-12-30.md) | The root encrypted, the hardware engine, the PIN, swap on `super`, OrangeFox, the fingerprint target in Qt, the signed repository |
| [2026-12-31](log/2026-12-31.md) | The graphics bug and the scrolling stutter solved, the security checks, the kernel patches sorted |
| [2027-01-01](log/2027-01-01.md) | Awake power: the 60 Hz drive, memory clock, Bluetooth and Wi-Fi at rest |
| [2027-01-02](log/2027-01-02.md) | An empty page less in Galaxy Companion, a quieter kernel log while charging, a whole fast charge |
| [Encryption plan, as it grew](log/2026-12-29-encryption-plan.md) | Questions and answers behind [ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md) |
| [Fingerprint checklist](log/2026-12-24-fingerprint-checklist.md) | The steps to a working fingerprint reader |
